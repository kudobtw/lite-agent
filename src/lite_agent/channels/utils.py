"""Shared utilities for channel adapters."""

from textwrap import wrap


def split_message(content: str, limit: int) -> list[str]:
    """Split text into chunks within a specified character limit.

    Args:
        content (str): Original message content.
        limit (int): Maximum character length of each chunk.

    Returns:
        list[str]: Message chunks in their original order.
    """
    return wrap(
        content,
        width=limit,
        replace_whitespace=False,
        drop_whitespace=False,
    )
