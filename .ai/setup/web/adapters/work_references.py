# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Resolve the Markdown reference graph within each Work skill."""

from html import unescape
from html.parser import HTMLParser
import re
from urllib.parse import urlsplit

from markdown import Markdown

from packaging_archive import _path


_INLINE_PATH = re.compile(r"(?:references|scripts)/[^\s]+")
_UNRESOLVED_LABEL = re.compile(r"\[[^\[\]\n]+\]\[[^\[\]\n]*\]")
_SAFE_STASH = re.compile(r"<pre><code(?: class=\"[^\"]*\")?>[^<]*</code></pre>\s*\Z")
_ENTITY = re.compile(r"&(?:#(?:[0-9]+|x[0-9a-f]+)|[a-z][a-z0-9]+);\Z", re.I)
_COMMENT = re.compile(r"<!--(?:(?!-->).)*-->\s*\Z", re.DOTALL)


class _UniqueDefinitions(dict):
    def __init__(self):
        super().__init__()
        self._labels = set()

    def __setitem__(self, key, value):
        normalized = " ".join(key.split()).casefold()
        if normalized in self._labels:
            raise ValueError(f"ambiguous Markdown reference label: {key}")
        self._labels.add(normalized)
        super().__setitem__(key, value)


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = []
        self.anchors = set()
        self.code = False
        self.pre = False

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag in {"a", "img"}:
            self.targets.append(fields["href" if tag == "a" else "src"])
        if "id" in fields:
            self.anchors.add(fields["id"])
        if tag == "pre":
            self.pre = True
        if tag == "code":
            self.code = True

    def handle_endtag(self, tag):
        if tag == "pre":
            self.pre = False
        if tag == "code":
            self.code = False

    def handle_data(self, data):
        if self.code and not self.pre:
            match = _INLINE_PATH.match(data)
            if match:
                self.targets.append(match[0])
        elif not self.pre and _UNRESOLVED_LABEL.search(data):
            raise ValueError("unresolved Markdown reference label")


def _parse(text):
    # Python-Markdown is part of the existing MkDocs build dependency set.
    parser = Markdown(extensions=["fenced_code", "toc"], extension_configs={"toc": {"toc_depth": 0}})
    parser.references = _UniqueDefinitions()
    rendered = parser.convert(text)
    if any(not (_COMMENT.fullmatch(entry) or _ENTITY.fullmatch(entry) or _SAFE_STASH.fullmatch(entry))
           for entry in parser.htmlStash.rawHtmlBlocks):
        raise ValueError("raw HTML is prohibited in Work skill references")
    links = _Links()
    links.feed(rendered)
    links.close()
    links.targets.extend(unescape(target) for target, _ in parser.references.values())
    return links


def _destination(source, target, root_depth):
    if not target or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in target):
        raise ValueError(f"invalid Markdown link in {source}")
    url = urlsplit(target)
    if url.scheme in {"https", "http"} and url.hostname and url.username is None and "\\" not in target:
        return None
    if url.scheme or url.netloc or "?" in target or "%" in target or url.path.startswith("/"):
        raise ValueError(f"prohibited Markdown reference in {source}: {target}")
    if not url.path:
        return source, url.fragment
    parts = source.split("/")[:-1]
    segments = url.path.split("/")
    if segments[0] == ".":
        segments.pop(0)
    while segments and segments[0] == "..":
        if len(parts) <= root_depth:
            raise ValueError(f"Markdown reference escapes its skill in {source}: {target}")
        parts.pop()
        segments.pop(0)
    _path("/".join(segments), emitted=True)
    return "/".join(parts + segments), url.fragment


def validate_references(documents, members, *, root_depth=2):
    """Validate all Markdown destinations against the same skill's member paths.

    Args:
        documents: Mapping from skill member paths to Markdown body strings.
        members: Mapping of canonical regular archive members.
        root_depth: Number of path components in the skill root.
    Raises:
        ValueError: A label, path, target or fragment is unsafe or unresolved.
    """
    graph = {}
    for path, text in documents.items():
        try:
            graph[path] = _parse(text)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    for source, links in graph.items():
        for target in links.targets:
            destination = _destination(source, target, root_depth)
            if destination is None:
                continue
            path, anchor = destination
            if path not in members or (anchor and (path not in graph or anchor not in graph[path].anchors)):
                raise ValueError(f"missing Markdown reference in {source}: {target}")
