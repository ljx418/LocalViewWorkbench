"""The real tokenizer of this machine, extracted and executed on the CPU.

The loader of this machine selects the text encoder by the structure of the
weights (``comfy/sd.py`` maps the Qwen3.5 shapes to the Qwen3.5 text
encoder). The string that the node happens to carry is not what selects it.
The tokenizer that the fixed model uses is therefore the one of
``comfy/text_encoders/qwen35.py``.

This module extracts that file with the ast module, takes the real class
``Qwen35ImageTokenizer`` with its real ``tokenize_with_weights`` and
executes it against a small CPU base class that only maps the vision markers
of the text to token ids. The template of the tokenizer and the binding of
the images are the real ones.

It proves the number and the order of the bound images. It proves nothing
about the vocabulary of the model and nothing about the meaning of the model.
No weight is loaded, no Comfy is imported and no GPU is used.
"""
import ast
import json
import math
import os
import re
import types
from pathlib import Path

import numpy as np

INSTALLED = Path(os.environ.get(
    "LVW_QWEN35_TOKENIZER",
    "/mnt/c/ComfyUI-aki-v2/ComfyUI/comfy/text_encoders/qwen35.py"))

VISION_BLOCK = "<|vision_start|><|image_pad|><|vision_end|>"
VIDEO_BLOCK = "<|vision_start|><|video_pad|><|vision_end|>"
IMAGE_TOKEN_ID = 151655
VIDEO_TOKEN_ID = 151656


def decision_constants(path=INSTALLED):
    """The literals of the template decision, with their exact bytes.

    The marker is a control token of the chat. It is read with
    ``ast.literal_eval`` and written down as the repr, as JSON and as the
    codepoints, so that no display can swallow it and turn it into an empty
    string.
    """
    source = Path(path).read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(source)
    found = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "startswith" and node.args
                and isinstance(node.args[0], ast.Constant)):
            value = ast.literal_eval(node.args[0])
            found.append({"line": node.lineno, "value": value, "repr": repr(value),
                          "json": json.dumps(value),
                          "codepoints": [hex(ord(character)) for character in value],
                          "length": len(value)})
    return found


def source_facts(path=INSTALLED):
    """The facts of the installed source that decide the binding."""
    source = Path(path).read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(source)
    facts = {"source": str(path), "class": None, "binds_in_order": None,
             "binds_every_image": None, "appends_the_prompt_last": None,
             "video_sampling_fps": None, "video_repeats_the_last_frame": None,
             "llama_template": None, "llama_template_images": None,
             "image_token_id_source": None, "video_token_id_source": None}
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "Qwen35ImageTokenizer":
            facts["class"] = node.name
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == "tokenize_with_weights":
                    body = ast.unparse(item)
                    facts["binds_in_order"] = "images[embed_count]" in body
                    facts["binds_every_image"] = "vision_block * len(images)" in body
                    facts["appends_the_prompt_last"] = "template.format(text)" in body
                if isinstance(item, ast.FunctionDef) and item.name == "video_embeds":
                    # The second sampling of the video branch lives in its own
                    # method: two frames per second and a repeated last frame.
                    video = ast.unparse(item)
                    facts["video_sampling_fps"] = 2.0 if "int(total / fps * 2)" in video else None
                    facts["video_repeats_the_last_frame"] = "indices.append(indices[-1])" in video
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Attribute) and target.attr in (
                        "llama_template", "llama_template_images"):
                    try:
                        facts[target.attr] = ast.literal_eval(node.value)
                    except (ValueError, SyntaxError):
                        pass
                if isinstance(target, ast.Attribute) and target.attr == "image_token_id":
                    facts["image_token_id_source"] = ast.unparse(node.value)
                if isinstance(target, ast.Attribute) and target.attr == "video_token_id":
                    facts["video_token_id_source"] = ast.unparse(node.value)
    return facts


class FakeClip:
    """The clip of the base tokenizer: only its vocabulary is used."""

    def __init__(self):
        self.tokenizer = FakeHFTokenizer()


class FakeHFTokenizer:
    """The vocabulary of the base tokenizer, with the two vision tokens."""

    def get_vocab(self):
        return {"<|image_pad|>": IMAGE_TOKEN_ID, "<|video_pad|>": VIDEO_TOKEN_ID}


class CpuBaseTokenizer:
    """The part of the base tokenizer that the real method uses.

    It maps the vision markers of the text to token ids and returns the
    structure that the real method walks over. The vocabulary of the model
    is not reproduced: only the two vision tokens matter for the binding.
    """

    def __init__(self, *args, **kwargs):
        # The real base stores the name of the clip and the clip itself under
        # that name; the class of the tokenizer reads it with getattr.
        name = kwargs.get("name", "clip")
        self.clip_name = name
        # The real base keeps the name of the clip in self.clip and the clip
        # itself under that name.
        self.clip = name
        setattr(self, self.clip, FakeClip())
        self.tokenizer = FakeHFTokenizer()

    def tokenize_with_weights(self, text, return_word_ids=False, disable_weights=True, **kwargs):
        tokens = []
        pattern = "(%s|%s)" % (re.escape(VISION_BLOCK), re.escape(VIDEO_BLOCK))
        for part in re.split(pattern, text):
            if not part:
                continue
            if part == VISION_BLOCK:
                tokens.append((self.image_token_id, 1.0))
            elif part == VIDEO_BLOCK:
                tokens.append((self.video_token_id, 1.0))
            else:
                tokens.append((0, 1.0))
        return {self.clip_name: [tokens]}


def _mapping_value(node):
    """The value of a module constant, with the dict(...) calls as plain dicts.

    The constants of the installed file are plain data. A ``dict(...)`` call
    is read as the keywords it carries, so the numbers of the model stay the
    numbers of the model.
    """
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError):
        pass
    if isinstance(node, ast.Dict):
        result = {}
        for key, value in zip(node.keys, node.values):
            if key is None:
                continue
            try:
                name = ast.literal_eval(key)
            except (ValueError, SyntaxError):
                continue
            inner = _mapping_value(value)
            # An entry that cannot be read stays empty instead of taking the
            # whole constant with it.
            result[name] = inner if inner is not None else {}
        return result
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "dict":
        result = {}
        for keyword in node.keywords:
            try:
                result[keyword.arg] = ast.literal_eval(keyword.value)
            except (ValueError, SyntaxError):
                return None
        return result
    return None


def load_real_tokenizer(path=INSTALLED):
    """The real class of the installed tokenizer, with the CPU base."""
    source = Path(path).read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(source)
    class_node = None
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "Qwen35ImageTokenizer":
            class_node = node
            break
    if class_node is None:
        raise AssertionError("the installed tokenizer class was not found")
    namespace = {"sd1_clip": types.SimpleNamespace(SD1Tokenizer=CpuBaseTokenizer),
                 "np": np, "math": math, "os": os, "re": re,
                 "__builtins__": __builtins__}
    # The module level constants that the class reads are taken from the
    # installed file itself, so the real numbers are the real ones.
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    value = _mapping_value(node.value)
                    if value is not None:
                        namespace[target.id] = value
    code = compile(ast.Module(body=[class_node], type_ignores=[]), str(path), "exec")
    exec(code, namespace)
    return namespace["Qwen35ImageTokenizer"]


def real_tokenizer(path=INSTALLED):
    """One instance of the real tokenizer, ready to tokenize."""
    return load_real_tokenizer(path)(embedding_directory=None, tokenizer_data={},
                                    model_type="qwen35_9b")


def tokenize_with_images(tokenizer, prompt, images, **kwargs):
    """The real method, with the given images."""
    return tokenizer.tokenize_with_weights(prompt, images=list(images), **kwargs)
