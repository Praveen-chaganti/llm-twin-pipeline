"""Tests for prompt construction."""

from retrieval.prompt_layer.data_to_prompt import DataToPromptLayer


def test_training_prompt():
    layer = DataToPromptLayer()
    prompt = layer.build_training_prompt(
        context="Some context here",
        topic="AI Trends",
        response="The response content",
        content_type="article",
    )
    assert "AI Trends" in prompt
    assert "Some context here" in prompt
    assert "The response content" in prompt
    assert "### System:" in prompt


def test_inference_prompt():
    layer = DataToPromptLayer()
    prompt = layer.build_inference_prompt(
        context="Context",
        topic="Topic",
        content_type="post",
    )
    assert "Topic" in prompt
    assert prompt.endswith("\n")
