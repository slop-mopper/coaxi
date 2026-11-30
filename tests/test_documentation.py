# test_documentation.py
# SPDX-License-Identifier: CC0-1.0
# This file was created by an AI model: openai/gpt-6.1-sol

"""Check reference signatures, guide snippets, and Pages deployment permissions."""

import ast
import inspect
import re
import subprocess
import sys
from collections import Counter
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from runpy import run_path
from types import UnionType
from functools import reduce
from operator import or_
from typing import Any, Literal, Self, TypeAliasType, get_args, get_origin, get_overloads, get_type_hints
from collections.abc import Iterable, Iterator, Mapping, Sequence

import coaxi
import pytest
from cocotb.types import Logic, LogicArray, Range
from cocotb.handle import HierarchyObject, LogicArrayObject, LogicObject, SimHandleBase


def _reference_entries() -> Iterator[tuple[Path, str, str, str]]:
	"""Read the explicit Python-domain declarations from the reference."""
	api = Path(__file__).resolve().parents[1] / "docs" / "api"
	pattern = r"^```\{py:(class|exception|method|function|type)\} ([^\n]+)\n(.*?)^```$"
	for path in sorted(api.glob("*.md")):
		text = path.read_text(encoding="utf-8")
		if path.stem in ("signed", "unsigned"):
			# The included handwritten method contracts are shared by both classes.
			# Expand them here as Sphinx does inside the enclosing class directive.
			name = path.stem.title()
			declaration, body = re.search(
				r"^````\{py:class\} ([^\n]+)\n(.*?)^````", text, re.MULTILINE | re.DOTALL
			).groups()
			body = body.split("```{include}", 1)[0]
			yield path, "class", declaration, body.split("```{py:class}", 1)[0]
			for match in re.finditer(pattern, body, re.MULTILINE | re.DOTALL):
				yield path, *match.groups()
			shared = (api.parent / "_numeric-methods.md").read_text(encoding="utf-8")
			for match in re.finditer(pattern, shared, re.MULTILINE | re.DOTALL):
				kind, declaration, body = match.groups()
				yield path, kind, f"{name}.{declaration}", body
		else:
			for match in re.finditer(pattern, text, re.MULTILINE | re.DOTALL):
				yield path, *match.groups()


def _reference_namespace(owner: Any) -> dict[str, Any]:
	"""Use the class's own type variable when evaluating its documented signature."""
	namespace = {
		**vars(coaxi),
		"Self": Self,
		"Literal": Literal,
		"Iterable": Iterable,
		"Sequence": Sequence,
		"Mapping": Mapping,
		"Logic": Logic,
		"LogicArray": LogicArray,
		"Range": Range,
		"HierarchyObject": HierarchyObject,
		"LogicObject": LogicObject,
		"LogicArrayObject": LogicArrayObject,
		"SimHandleBase": SimHandleBase,
	}
	type_parameters = getattr(owner, "__type_params__", ())
	if type_parameters:
		namespace["T"] = type_parameters[0]
	return namespace


def _public_annotation(annotation: Any) -> Any:
	"""Expand private aliases and normalise evaluated None return annotations."""
	if annotation is type(None):
		return None
	if isinstance(annotation, TypeAliasType) and annotation.__name__.startswith("_"):
		return _public_annotation(annotation.__value__)
	if get_origin(annotation) is UnionType:
		return reduce(or_, (_public_annotation(part) for part in get_args(annotation)))
	return annotation


def _documented_signature(text: str, namespace: dict[str, Any]) -> inspect.Signature:
	"""Parse the declaration without executing a function body."""
	node = ast.parse(f"def _documented{text}:\n\tpass\n").body[0]
	assert isinstance(node, ast.FunctionDef)
	parameters: list[inspect.Parameter] = []

	def add(argument: ast.arg, kind: inspect._ParameterKind, default: ast.expr | None = None) -> None:
		assert argument.annotation is not None
		parameters.append(
			inspect.Parameter(
				argument.arg,
				kind,
				default=inspect.Parameter.empty if default is None else ast.literal_eval(default),
				annotation=eval(ast.unparse(argument.annotation), namespace),
			)
		)

	positional = node.args.posonlyargs + node.args.args
	defaults = [None] * (len(positional) - len(node.args.defaults)) + list(node.args.defaults)
	for index, (argument, default) in enumerate(zip(positional, defaults, strict=True)):
		kind = (
			inspect.Parameter.POSITIONAL_ONLY
			if index < len(node.args.posonlyargs)
			else inspect.Parameter.POSITIONAL_OR_KEYWORD
		)
		add(argument, kind, default)
	if node.args.vararg is not None:
		add(node.args.vararg, inspect.Parameter.VAR_POSITIONAL)
	for argument, default in zip(node.args.kwonlyargs, node.args.kw_defaults, strict=True):
		add(argument, inspect.Parameter.KEYWORD_ONLY, default)
	if node.args.kwarg is not None:
		add(node.args.kwarg, inspect.Parameter.VAR_KEYWORD)
	assert node.returns is not None
	return inspect.Signature(parameters, return_annotation=eval(ast.unparse(node.returns), namespace))


def _implemented_signature(function: Any) -> inspect.Signature:
	"""Resolve annotations and omit the implicit instance or class parameter."""
	signature = inspect.signature(function)
	hints = get_type_hints(function.__init__ if inspect.isclass(function) else function)
	return signature.replace(
		parameters=[
			p.replace(annotation=_public_annotation(hints.get(p.name, p.annotation)))
			for p in signature.parameters.values()
			if p.name not in ("self", "cls")
		],
		return_annotation=_public_annotation(hints.get("return", signature.return_annotation)),
	)


def test_reference_matches_public_api() -> None:
	"""Check export coverage, separate class pages, and typed parameter/return contracts."""
	config = run_path(str(Path(__file__).resolve().parents[1] / "docs" / "conf.py"))
	assert "fieldlist" in config["myst_enable_extensions"], "parameter fields must render as structured lists"
	assert config["python_maximum_signature_line_length"] == 88
	assert config["python_trailing_comma_in_multi_line_signatures"] is True
	exports: set[str] = set()
	methods: dict[str, set[str]] = {}
	class_pages: set[tuple[Path, str]] = set()
	numeric_overloads: dict[str, list[inspect.Signature]] = {}
	for path, kind, declaration, body in _reference_entries():
		name = re.split(r"[\[(]", declaration, maxsplit=1)[0]
		owner_name, _, member_name = name.partition(".")
		owner = getattr(coaxi, owner_name)
		namespace = _reference_namespace(owner)
		if kind == "method":
			actual = getattr(owner, member_name)
			methods.setdefault(owner_name, set()).add(member_name)
		else:
			exports.add(name)
			actual = owner
		if kind in ("class", "exception"):
			class_pages.add((path, name))
		if kind == "type":
			definition = re.search(r"^:annotation: = (.+)$", body, re.MULTILINE)
			assert definition is not None, name
			assert eval(definition[1], namespace) == owner.__value__, name
			continue
		if "(" not in declaration:
			assert kind == "class" and name in ("Payload", "AxiLiteResponse")
			continue  # Protocols and enumeration members are documented without constructors.
		signature_text = declaration[declaration.index("(") :]
		documented = _documented_signature(signature_text, namespace)
		parameters = documented.parameters
		field_types = dict(re.findall(r"^  - `(\w+): (.+)`\n\n    \S", body, re.MULTILINE))
		assert set(field_types) == set(parameters), name
		for parameter_name, parameter in parameters.items():
			assert parameter.annotation is not inspect.Parameter.empty, (name, parameter_name)
			assert eval(field_types[parameter_name], namespace) == parameter.annotation, (name, parameter_name)
		assert (":Parameters:" in body) == bool(parameters), name
		assert ":returns: " in body and ":rtype:" not in body, name
		assert ":param " not in body and ":type " not in body, name
		assert documented.return_annotation is not inspect.Signature.empty, name
		if kind == "exception":
			assert issubclass(owner, Exception)
			assert list(parameters) == ["args"]  # BaseException has no inspectable signature.
		else:
			function = actual.__init__ if inspect.isclass(actual) else actual
			overloads = get_overloads(function) if owner_name in ("Signed", "Unsigned") else []
			if overloads:
				numeric_overloads.setdefault(name, []).append(documented)
			else:
				# Constructor inference for the generic endpoints is checked by test_typing.py.
				implemented = _implemented_signature(actual)
				assert documented == implemented, (name, documented, implemented)
			assert (":async:" in body) == inspect.iscoroutinefunction(actual), name
	assert exports == set(coaxi.__all__)
	assert len(class_pages) == len({path for path, _ in class_pages}), "each public class needs its own page"
	for name, documented_forms in numeric_overloads.items():
		owner, _, method = name.partition(".")
		function = getattr(getattr(coaxi, owner), method or "__init__")
		implemented = [_implemented_signature(overload) for overload in get_overloads(function)]
		assert Counter(documented_forms) == Counter(implemented), (name, documented_forms, implemented)
	for name in exports:
		owner = getattr(coaxi, name)
		if not inspect.isclass(owner) or issubclass(owner, Exception):
			continue
		# Enum.__dir__ omits instance methods defined on the class.
		public_methods = {
			member
			for member in set(dir(owner)) | vars(owner).keys()
			if not member.startswith("_")
			and (inspect.isfunction(value := getattr(owner, member)) or inspect.ismethod(value))
		}
		assert methods.get(name, set()) == public_methods, name


class _ArticleMarkup(HTMLParser):
	"""Collect article prose while excluding rendered code and literal examples."""

	def __init__(self) -> None:
		super().__init__()
		self.prose: list[str] = []
		self._in_article = False
		self._literal_depth = 0

	def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
		"""Track the article and its literal content."""
		if tag == "article":
			self._in_article = True
		if self._in_article and tag in ("pre", "code", "script", "style"):
			self._literal_depth += 1

	def handle_endtag(self, tag: str) -> None:
		"""Finish literal content or the article."""
		if self._in_article and tag in ("pre", "code", "script", "style"):
			self._literal_depth -= 1
		if tag == "article":
			self._in_article = False

	def handle_data(self, data: str) -> None:
		"""Collect text that should have had its Markdown markup interpreted."""
		if self._in_article and not self._literal_depth:
			self.prose.append(data)


def test_rendered_reference_layout(tmp_path: Path) -> None:
	"""Check site-wide code styling, field layouts, and multiline signatures."""
	for module in ("sphinx", "myst_parser", "furo"):
		pytest.importorskip(module, reason="the rendered layout check needs the docs dependency group")
	root = Path(__file__).resolve().parents[1]
	subprocess.run(
		[
			sys.executable,
			"-m",
			"sphinx",
			"-M",
			"html",
			str(root / "docs"),
			str(tmp_path),
			"-E",
			"-a",
			"-n",
			"-W",
			"--keep-going",
		],
		cwd=root,
		capture_output=True,
		text=True,
		check=True,
		timeout=120,
	)
	site = tmp_path / "html"
	index = (site / "index.html").read_text(encoding="utf-8")
	assert re.search(r'<link\b[^>]*\bhref="_static/code\.css(?:\?[^"]*)?"', index)
	css = (site / "_static" / "code.css").read_text(encoding="utf-8")
	assert re.search(r"\bpre\s*\{\s*tab-size:\s*4\s*;", css)
	expected_fields: dict[Path, list[str]] = {}
	expected_returns: Counter[Path] = Counter()
	for path, kind, declaration, body in _reference_entries():
		if kind == "type" or "(" not in declaration:
			continue
		expected_fields.setdefault(path, []).extend(re.findall(r"^  - `(.+)`$", body, re.MULTILINE))
		expected_returns[path] += 1
	guide = root / "docs" / "numeric.md"
	expected_fields[guide] = ["other: Self | int | Logic | object", "count: int", "item: int | slice"]
	expected_returns[guide] = 1
	for path, fields in expected_fields.items():
		output = tmp_path / "html" / path.relative_to(root / "docs").with_suffix(".html")
		html = output.read_text(encoding="utf-8")
		labels = re.findall(r"<li><p><code\b[^>]*>(.*?)</code></p>\s*<p>\S", html, re.DOTALL)
		rendered_fields = [unescape(re.sub(r"<[^>]+>", "", label)) for label in labels]
		assert Counter(rendered_fields) == Counter(fields), path
		assert html.count(">Returns<span") == expected_returns[path], path
		assert "Return type" not in html, path
		if path == guide:
			parameters = re.search(
				r"<dt\b[^>]*>Parameters<span[^>]*>:</span></dt>\s*<dd\b[^>]*><ul>(.*?)</ul>\s*</dd>",
				html,
				re.DOTALL,
			)
			assert parameters is not None, "operator parameters must form a field containing one list"
			assert parameters[1].count("<li>") == 3, "operator parameters must be sibling list items"
			assert "<ul>" not in parameters[1], "operator parameters must not nest inside another parameter"
	for path in sorted((root / "docs").rglob("*.md")):
		if "_build" in path.parts or path.name.startswith("_"):
			continue
		output = tmp_path / "html" / path.relative_to(root / "docs").with_suffix(".html")
		article = _ArticleMarkup()
		article.feed(output.read_text(encoding="utf-8"))
		assert article.prose, path
		prose = "".join(article.prose)
		assert "`" not in prose, (path, "inline-code delimiters must not appear in rendered prose")
		assert not re.search(r"\{(?:py:\w+|ref|doc|download)\}", prose), (path, "unprocessed MyST role")
	for name, page in (("AxiStreamBus", "bus"), ("AxiStreamSource", "source"), ("AxiStreamSink", "sink")):
		html = (tmp_path / "html" / "api" / f"{page}.html").read_text(encoding="utf-8")
		signature = html.split(f'id="coaxi.{name}">', maxsplit=1)[1].split("</dt>", maxsplit=1)[0]
		parameters = inspect.signature(getattr(coaxi, name)).parameters.values()
		line_count = len(parameters) + int(any(p.kind is inspect.Parameter.KEYWORD_ONLY for p in parameters))
		assert "<dl>" in signature and "</dl>" in signature, name
		assert signature.count('<dd><em class="sig-param">') == line_count, name
		assert 'class="sig-return"' in signature, name


def test_guide_python_syntax_and_tested_examples() -> None:
	"""Parse Python snippets and check that example pages include tested sources."""
	docs = Path(__file__).resolve().parents[1] / "docs"
	for path in docs.rglob("*.md"):
		if "_build" in path.parts:
			continue
		text = path.read_text(encoding="utf-8")
		assert "SPDX-License-Identifier:" not in text, path
		for code in re.findall(r"^```python\n(.*?)^```", text, re.MULTILINE | re.DOTALL):
			ast.parse(code, filename=str(path))
	examples = {
		"loopback": ("stream_loopback", "example", 8),
		"custom-payload": ("custom_payload", "custom_payload", 7),
		"backpressure": ("backpressure", "backpressure", 7),
		"interleaved": ("interleaved", "interleaved", 7),
		"no-ready": ("no_ready", "no_ready", 7),
		"reset-recovery": ("reset_recovery", "reset_recovery", 7),
		"lite-registers": ("lite_registers", "lite_registers", 7),
	}
	for page, (module, suite, first_line) in examples.items():
		text = (docs / "examples" / f"{page}.md").read_text(encoding="utf-8")
		source_directive = (
			f"```{{literalinclude}} ../../examples/{module}.py\n:language: python\n:lines: {first_line}-\n```"
		)
		assert source_directive in text, page
		assert f"uv run --locked pytest -q tests/test_simulation.py -k {suite}\n" in text
	custom = (docs / "examples" / "custom-payload.md").read_text(encoding="utf-8")
	assert "```{literalinclude} ../../examples/iq_loopback.vhd\n:language: vhdl\n:lines: 5-\n```" in custom


def test_pages_workflow_permissions() -> None:
	"""Pull requests build without deployment credentials; only master can publish."""
	root = Path(__file__).resolve().parents[1]
	workflow = (root / ".github/workflows/docs.yml").read_text(encoding="utf-8")
	build, deploy = workflow.split("\n  deploy:\n", maxsplit=1)
	assert "\n  pull_request:\n    branches:\n      - master\n" in build
	assert "\n  push:\n    branches:\n      - master\n" in build
	assert "\n  workflow_dispatch:\n" in build
	assert "\npermissions: {}\n" in build
	assert "\n    permissions:\n      contents: read\n" in build
	assert "pages: write" not in build
	assert "id-token: write" not in build
	assert "pull_request_target" not in workflow
	assert "persist-credentials: false" in build
	assert "uv sync --locked --no-dev --group docs" in build
	assert "uv run --locked --no-dev --group docs sphinx-build -M html docs docs/_build -n -W --keep-going" in build
	assert "uv run --locked --no-dev --group docs sphinx-build -M doctest docs docs/_build -n -W --keep-going" in build
	guard = "if: github.ref == 'refs/heads/master' && github.event_name != 'pull_request'"
	upload = build.split("- name: Upload the Pages site\n", maxsplit=1)[1]
	assert guard in upload
	assert "uses: actions/upload-pages-artifact@fc324d3547104276b827a68afc52ff2a11cc49c9" in upload
	assert "\n          name: github-pages\n          path: docs/_build/html\n" in upload
	assert guard in deploy
	assert "needs: build" in deploy
	assert "\n    permissions:\n      pages: write\n      id-token: write\n" in deploy
	assert "name: github-pages" in deploy
	assert "actions/checkout@" not in deploy
	assert "\n        run:" not in deploy
	assert deploy.count("uses:") == 1
	assert "uses: actions/deploy-pages@368f82528645a54fb793d4d04e342629a3f51346" in deploy
	assert "\n          artifact_name: github-pages\n" in deploy
