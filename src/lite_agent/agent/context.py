"""System prompt construction, token estimation, and inference context management."""

import json
from pathlib import Path

import tiktoken

from lite_agent.core.schemas import InferenceContext, Message, ToolDefinition
from lite_agent.exceptions.runtime import ExceededContextBudget


class TokenEstimator:
    """Estimates the token consumption of model inference contexts.

    Uses tiktoken to estimate the token counts of text, messages,
    tool definitions, and complete inference contexts. Estimates may
    differ from actual provider-reported token usage.
    """

    def __init__(self, encoding: str = "o200k_base") -> None:
        """Initialize the token estimator.

        Args:
            encoding (str): Name of the tokenizer encoding.
                Defaults to "o200k_base".

        Raises:
            ValueError: If the specified encoding is unknown.
        """
        self.encoding = tiktoken.get_encoding(encoding)

    def count_tool(self, tool: ToolDefinition) -> int:
        """Estimate the token count of a serialized tool definition.

        Excludes the executable handler, as it is not transmitted to
        the model.

        Args:
            tool (ToolDefinition): Tool definition to evaluate.

        Returns:
            int: Estimated tool definition token count.
        """
        data = {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            },
        }

        return self.count_text(json.dumps(data, ensure_ascii=False))

    def count_context(self, context: InferenceContext) -> int:
        """Estimate the total input token count of an inference context.

        Accounts for the system prompt, conversation messages, and
        tool definitions.

        Args:
            context (InferenceContext): Inference context to evaluate.

        Returns:
            int: Estimated total input token count.
        """
        total = self.count_text(context.system_prompt or "")

        total += sum(self.count_message(message) for message in context.messages)

        total += sum(self.count_tool(tool) for tool in (context.tools or []))

        return total

    def count_text(self, text: str) -> int:
        """Count the tokens in the supplied text.

        Args:
            text (str): Text to tokenize.

        Returns:
            int: Number of tokens in the text.
        """
        return len(self.encoding.encode_ordinary(text))

    def count_message(self, message: Message) -> int:
        """Estimate the token count of a conversation message.

        Args:
            message (Message): Message to evaluate, including its content,
                role, and associated tool call information.

        Returns:
            int: Estimated message token count.
        """
        return self.count_text(message.model_dump_json(exclude_none=True))


class PromptBuilder:
    """Constructs system prompts from workspace instruction files.

    Reads instruction files dynamically, allowing changes to take effect
    without restarting the gateway.
    """

    def __init__(self, prompt_files: dict[str, Path]) -> None:
        """Initialize the prompt builder.

        Args:
            prompt_files (dict[str, Path]): Mapping of instruction names
                to their corresponding file paths.
        """
        self.prompt_files = prompt_files

    def build(self) -> str:
        """Assemble the system prompt from workspace instruction files.

        Reads each instruction file and combines its contents into a
        structured Markdown prompt, skipping empty files.

        Returns:
            str: The assembled system prompt.

        Raises:
            OSError: If an instruction file cannot be read.
            UnicodeDecodeError: If an instruction file contains invalid UTF-8.
        """
        sections: list[str] = []

        for name, path in self.prompt_files.items():
            content = path.read_text(encoding="utf-8")
            if not content:
                continue

            sections.append(f"# {name.upper()}.md\n\n{content}")

        return "\n\n".join(sections)


class ContextBuilder:
    """Constructs and manages model inference contexts.

    Combines system instructions, conversation history, and available
    tools while enforcing a configurable estimated input token budget.

    Preserves the original conversation history when truncating context.
    """

    def __init__(
        self,
        prompt_builder: PromptBuilder,
        token_estimator: TokenEstimator,
        max_input_tokens: int,
        tools: list[ToolDefinition] | None = None,
    ) -> None:
        """Initialize the context builder.

        Args:
            prompt_builder (PromptBuilder): Builder responsible for system
                prompt construction.
            token_estimator (TokenEstimator): Estimator used to calculate
                context token consumption.
            max_input_tokens (int): Maximum estimated input token budget.
            tools (list[ToolDefinition] | None): Default tools exposed
                to the model. Defaults to None.

        Raises:
            ValueError: If the input token budget is not positive.
        """
        self.prompt_builder = prompt_builder
        self.token_estimator = token_estimator
        self.max_input_tokens = max_input_tokens
        self.tools = tools or []

    @staticmethod
    def _group_turns(history: list[Message]) -> list[list[Message]]:
        """Group conversation messages into user-initiated turns.

        Keeps assistant responses, tool calls, and tool results together
        to establish safe context truncation boundaries.

        Args:
            history (list[Message]): Conversation messages in chronological order.

        Returns:
            list[list[Message]]: Grouped conversation turns in chronological order.
        """
        turns: list[list[Message]] = []
        current: list[Message] = []

        for message in history:
            if message.role == "user" and current:
                turns.append(current)
                current = []

            current.append(message)

        if current:
            turns.append(current)

        return turns

    def _truncate_history(self, context: InferenceContext) -> list[Message]:
        """Select the most recent conversation turns within the token budget.

        Reserves space for the system prompt, tool definitions, and current
        conversation turn before retaining older turns. Preserves chronological
        order without modifying the original history.

        Args:
            context (InferenceContext): Context containing the complete history,
                system prompt, and tool definitions.

        Returns:
            list[Message]: Selected conversation messages within the estimated
                available token budget.

        Raises:
            ExceededContextBudget: If the system prompt, tool definitions,
                or mandatory current turn cannot fit within the budget.
        """
        base_context = context.model_copy(update={"messages": []})
        available = self.max_input_tokens - self.token_estimator.count_context(
            base_context
        )

        if available < 0:
            raise ExceededContextBudget(
                "System prompt and or tools exceed context budget. "
                "Try using a lighter implementation or increase your context budget."
            )

        turns = self._group_turns(context.messages)
        selected: list[list[Message]] = []

        for turn in reversed(turns):
            tokens = sum(
                self.token_estimator.count_message(message) for message in turn
            )

            if tokens > available:
                if not selected:
                    raise ExceededContextBudget(
                        "Current agent turn exceeds context budget. "
                        "You may need to increase your context budget."
                    )
                break

            selected.append(turn)
            available -= tokens

        return [message for turn in reversed(selected) for message in turn]

    def build(
        self,
        history: list[Message],
        *,
        override_system_prompt: str | None = None,
        override_tools: list[ToolDefinition] | None = None,
    ) -> InferenceContext:
        """Construct an inference context within the configured token budget.

        Uses the default system prompt and tool definitions unless explicitly
        overridden. Truncates older conversation turns when necessary.

        Args:
            history (list[Message]): Complete conversation history.
            override_system_prompt (str | None): Replacement system prompt.
                Defaults to None.
            override_tools (list[ToolDefinition] | None): Replacement tool
                definitions. Defaults to None.

        Returns:
            InferenceContext: Constructed context ready for model inference.

        Raises:
            ExceededContextBudget: If the mandatory context exceeds the
                configured input token budget.
        """
        context = InferenceContext(
            messages=history,
            tools=override_tools if override_tools is not None else self.tools,
            system_prompt=(
                override_system_prompt
                if override_system_prompt is not None
                else self.prompt_builder.build()
            ),
        )

        token_count = self.token_estimator.count_context(context)

        if token_count > self.max_input_tokens:
            context = context.model_copy(
                update={"messages": self._truncate_history(context)}
            )

        return context
