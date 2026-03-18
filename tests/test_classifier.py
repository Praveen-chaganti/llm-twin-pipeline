"""Tests for content classifier."""

from streaming.classification.classifier import classify_content
from data_collection.models import ContentType


def test_classify_github_source():
    assert classify_content("any text", source="github") == ContentType.CODE


def test_classify_linkedin_source():
    assert classify_content("any text", source="linkedin") == ContentType.POST


def test_classify_code_by_content():
    code = """
import torch
from transformers import AutoModelForCausalLM

def load_model():
    model = AutoModelForCausalLM.from_pretrained("gpt2")
    return model
"""
    assert classify_content(code) == ContentType.CODE


def test_classify_short_post():
    text = "Just launched our new product! Check it out at example.com"
    assert classify_content(text) == ContentType.POST


def test_classify_long_article():
    text = " ".join(["This is a sentence about machine learning."] * 100)
    assert classify_content(text) == ContentType.ARTICLE
