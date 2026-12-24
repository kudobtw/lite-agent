import asyncio
from typing import Any

from ddgs import DDGS
from pydantic import BaseModel

from lite_agent.core.schemas import ToolDefinition


class WebSearchParams(BaseModel):
    query: str
    max_results: int


class ReadURLParams(BaseModel):
    url: str


async def web_search(query: str, max_results: int) -> list[dict[str, Any]]:
    def run() -> list[dict[str, Any]]:
        with DDGS(timeout=15) as ddgs:
            return ddgs.text(
                query, max_results=max_results, backend="auto", region="wt-wt"
            )

    return await asyncio.to_thread(run)


async def read_url(url: str) -> dict[str, str | bytes]:
    def run() -> dict[str, str | bytes]:
        with DDGS(timeout=30) as ddgs:
            return ddgs.extract(url, fmt="text_markdown")

    return await asyncio.to_thread(run)


web_search_tool = ToolDefinition(
    name="web_search",
    description="Search the web with a text query",
    parameters=WebSearchParams.model_json_schema(),
    handler=web_search,
)

read_url_tool = ToolDefinition(
    name="read_url",
    description="Extract the contents of a web page (provided URL)",
    parameters=ReadURLParams.model_json_schema(),
    handler=read_url,
)
