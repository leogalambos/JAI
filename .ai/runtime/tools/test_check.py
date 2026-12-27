#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Check that code is accompanied by tests, against the testing standard (it-role-library/standards/testing.md).

For production code — errors:
    missing-test-file          no test file for it by the language's convention (FooTest, test_foo.py, foo.test.ts …)
    untested                   a public function or method that no related test calls
    missing-integration-test   code that talks to a database, an HTTP service, a broker or a cloud SDK, with no
                               integration test exercising it (FooIT, @Testcontainers, pytest.mark.integration …)
For test code — warnings:
    no-assertion               a test that asserts nothing
    sleep                      a test that sleeps instead of controlling time
    disabled                   a disabled or skipped test without a ticket or reason
    mocks-subject              a test that mocks the class it is testing

    test_check.py PATH... [--json] [--errors-only]
    test_check.py selftest

Only code inside a project (pom.xml, build.gradle, package.json, pyproject.toml, requirements.txt, go.mod, *.csproj …)
is held to it. Public elements are recognised by doc_check.py, so both checks agree on what is public. This is a
static presence check. Python and Node calls must resolve to the inspected module and reach an assertion.
Optional ci/test-evidence.json records bind indirect observations to exact source and test bytes. A static
binding is not evidence that a test passed, exercised every branch, or received independent review.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import sys

for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles default to a code page, not UTF-8
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
sys.argv = [a.encode("utf-8", "surrogateescape").decode("utf-8", "replace") for a in sys.argv]
sys.dont_write_bytecode = True        # no __pycache__ inside an installed library: nothing left behind on uninstall
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import doc_check  # noqa: E402  (shares the recognition of public declarations)

DESCRIPTORS = ("pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts", "package.json",
               "pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "pytest.ini", "tox.ini", "go.mod",
               "Cargo.toml")
SKIP = doc_check.SKIP_DIRS
_LANG = {**doc_check.LANG, '.cjs': 'ts'}
TEST_DIR_PARTS = {"test", "tests", "__tests__", "spec", "it", "integrationtest", "integration-test", "testing"}
TEST_NAME = re.compile(r"(^test_.*\.py$|_test\.(py|go)$|(Test|Tests|IT|IntegrationTest|Spec)\.(java|kt|cs)$|"
                       r"^Test\w+\.(java|kt)$|\.(test|spec|int\.test|integration\.test)\.(?:[jt]sx?|[cm]js)$)")
NOT_TESTABLE = {"toString", "equals", "hashCode", "main", "__repr__", "__str__", "__eq__", "__hash__", "String"}
ACCESSOR = re.compile(r"^(get|is|has|set)[A-Z]")
BOUNDARY = {
    "java": re.compile(r"^\s*import\s+(static\s+)?(java\.sql|javax\.sql|jakarta\.persistence|javax\.persistence|"
                       r"org\.springframework\.(jdbc|data|web\.client|web\.reactive\.function\.client|kafka|amqp)|"
                       r"org\.hibernate|java\.net\.http|okhttp3|org\.apache\.(http|hc|kafka)|jakarta\.jms|javax\.jms|"
                       r"software\.amazon\.awssdk|com\.amazonaws|redis\.clients|io\.lettuce|com\.mongodb|org\.mongodb)",
                       re.M),
    "python": re.compile(r"^\s*(import|from)\s+(sqlite3|psycopg2?|pymysql|mysql|sqlalchemy|requests|httpx|aiohttp|"
                         r"urllib\.request|boto3|botocore|redis|pymongo|kafka|pika|confluent_kafka|asyncpg)\b", re.M),
    "ts": re.compile(r"""(from|require\()\s*['"](pg|mysql2?|mongodb|mongoose|redis|ioredis|axios|node-fetch|kafkajs|"""
                     r"""amqplib|@aws-sdk/[\w-]+|@prisma/client|typeorm|sequelize|knex)['"]|\bfetch\(""", re.M),
    "csharp": re.compile(r"^\s*using\s+(System\.Data|Microsoft\.Data\.SqlClient|Npgsql|Microsoft\.EntityFrameworkCore|"
                         r"System\.Net\.Http|Amazon\.|StackExchange\.Redis|Confluent\.Kafka|RabbitMQ)", re.M),
    "go": re.compile(r'"(database/sql|net/http|github\.com/jackc/pgx[\w/]*|github\.com/(go-)?redis/[\w/-]*|'
                     r'go\.mongodb\.org/[\w/-]*|github\.com/segmentio/kafka-go|github\.com/aws/aws-sdk-go[\w/-]*)"'),
}
BOUNDARY["kotlin"] = BOUNDARY["java"]
INTEGRATION_MARK = re.compile(r"@Testcontainers|@SpringBootTest|@DataJpaTest|@JdbcTest|@DataMongoTest|@JooqTest|"
                              r"pytest\.mark\.integration|testcontainers|//\s*go:build\s+integration|"
                              r"WebApplicationFactory|GenericContainer|PostgreSQLContainer", re.I)
INTEGRATION_NAME = re.compile(r"(IT|IntegrationTest)\.(java|kt|cs)$|\.(int|integration)\.test\.(?:[jt]sx?|[cm]js)$|"
                              r"(^|[\\/])(integration|integrationTest|it)[\\/]", re.I)


def finding(path, line, sev, rule, msg, key=""):
    """Build one result: file, line, severity (error or warning), rule, message and a stable key."""
    return {"file": path, "line": line, "severity": sev, "rule": rule, "message": msg, "key": key}


def project_root(path):
    """The nearest folder above path holding a build or project descriptor, or None outside any project."""
    d = os.path.dirname(os.path.abspath(path)) if not os.path.isdir(path) else os.path.abspath(path)
    while True:
        try:
            names = os.listdir(d)
        except OSError:
            names = []
        if any(n in DESCRIPTORS or n.endswith((".csproj", ".sln", ".fsproj")) for n in names):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def is_test_path(path):
    """True for a test source file, by folder (src/test, tests, __tests__ …) or by name (FooTest, test_foo …)."""
    norm = path.replace("\\", "/")
    parts = [p.lower() for p in norm.split("/")[:-1]]
    return bool(TEST_NAME.search(os.path.basename(path))) or any(p in TEST_DIR_PARTS for p in parts) \
        or "/src/test/" in norm or any(p.endswith(".tests") for p in parts)


def generated(path):
    """True for vendored, generated or build-output code, which carries no test obligation."""
    return any(p in SKIP for p in re.split(r"[\\/]", path)[:-1])


_TEST_CACHE = {}


def _test_files(root):
    """Every test source file in the project at root, as {path: text}; cached per root for one run."""
    if root not in _TEST_CACHE:
        found = {}
        for dp, dirs, fs in os.walk(root):
            dirs[:] = [x for x in dirs if x not in SKIP and not x.startswith(".")]
            for f in fs:
                p = os.path.join(dp, f)
                if _LANG.get(os.path.splitext(f)[1].lower()) and is_test_path(p) and not os.path.islink(p):
                    try:
                        found[p] = open(p, encoding="utf-8", errors="replace").read()
                    except OSError:
                        pass
        _TEST_CACHE[root] = found
    return _TEST_CACHE[root]


def subject_names(path, lang):
    """The names a test uses to refer to this file's code: the class or module name, and for Python its import path."""
    stem = os.path.splitext(os.path.basename(path))[0]
    names = {stem}
    if lang == "python":
        names.add(stem)
    if lang == "ts":
        names |= {stem, re.sub(r"[-_](\w)", lambda m: m.group(1).upper(), stem)}
    return names


def expected_test_files(path, lang):
    """The test file names the language's convention gives this production file."""
    stem = os.path.splitext(os.path.basename(path))[0]
    ext = os.path.splitext(path)[1]
    return {"java": [f"{stem}Test.java", f"{stem}Tests.java", f"{stem}IT.java", f"Test{stem}.java"],
            "kotlin": [f"{stem}Test.kt", f"{stem}Tests.kt", f"{stem}IT.kt"],
            "python": [f"test_{stem}.py", f"{stem}_test.py"],
            "ts": [f"{stem}.test{ext}", f"{stem}.spec{ext}", f"{stem}.int.test{ext}"],
            "csharp": [f"{stem}Tests.cs", f"{stem}Test.cs"],
            "go": [f"{stem}_test.go"]}.get(lang, [])


def testable(e, lang):
    """True for a public function or method with behaviour a test must exercise."""
    kind, name, _line, overrides = e
    if kind not in ("function", "method") or overrides or name in NOT_TESTABLE:
        return False
    if lang in ("java", "kotlin", "csharp") and ACCESSOR.match(name):
        return False
    return not (lang == "python" and name.startswith("__"))


_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
_INDEX = {}
_SCAN_RECORDS = {}
_SCANNING = False


def _qualified_symbols(path, elements):
    """Distinguish same-named declarations in separate Python classes."""
    if path.suffix != '.py':
        return {line: name for _, name, line, _ in elements}
    try:
        tree = ast.parse(path.read_bytes())
    except SyntaxError:
        return {line: name for _, name, line, _ in elements}

    def visit(body, prefix=''):
        for item in body:
            if isinstance(item, _FUNCTIONS):
                yield item.lineno, prefix + item.name
            elif isinstance(item, ast.ClassDef):
                yield from visit(item.body, prefix + item.name + '.')

    return dict(visit(tree.body))


def _python_nodes(tree):
    """Enumerate direct test declarations and their class or module helpers."""
    for assignment in tree.body:
        if isinstance(assignment, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == 'pytestmark' for target in assignment.targets):
            if re.search(r'\b(skip|skipif|xfail)\b', ast.unparse(assignment.value)):
                return
    for scope in [tree, *(n for n in tree.body if isinstance(n, ast.ClassDef))]:
        prefix = scope.name + '::' if isinstance(scope, ast.ClassDef) else ''
        declarations = [n for n in scope.body if isinstance(n, _FUNCTIONS)]
        helpers = {n.name: n for n in declarations}
        for test in declarations:
            if test.name.startswith('test_') and not _disabled(test, scope):
                yield prefix + test.name, test, helpers


def _disabled(test, scope):
    """Reject disabled tests and conditional skips without assuming a runtime environment."""
    decorators = test.decorator_list + getattr(scope, 'decorator_list', [])
    return any(re.search(r'(^|\.)(skip|skipif|skipUnless|skipIf|xfail)(\(|$)', ast.unparse(d))
               for d in decorators)


def _impossible_assertion(test):
    """Reject explicit false constants and unreachable chained comparisons."""
    if isinstance(test, ast.Constant):
        return not test.value
    if isinstance(test, ast.Compare) and isinstance(test.left, ast.Constant):
        right = test.comparators[0]
        if isinstance(right, ast.Constant) and isinstance(test.ops[0], ast.Eq):
            return test.left.value != right.value
    return False


def _observations(function, helpers, seen=None):
    """Yield explicit assertions and assignments on straight-line execution paths."""
    seen = set() if seen is None else seen
    if function in seen:
        return
    seen.add(function)
    local = {item.name: item for item in function.body if isinstance(item, _FUNCTIONS)}
    pending = list(reversed(function.body))
    while pending:
        statement = pending.pop()
        if isinstance(statement, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
            break
        if isinstance(statement, ast.Assert):
            if _impossible_assertion(statement.test):
                break
            if not isinstance(statement.test, ast.Constant):
                yield statement
        elif isinstance(statement, (ast.Assign, ast.AnnAssign, ast.Import, ast.ImportFrom)):
            yield statement
        elif isinstance(statement, ast.With):
            checked = False
            for item in statement.items:
                call = item.context_expr
                if isinstance(call, ast.Call) and _assertion_call(call):
                    yield call
                    checked = True
            if checked:
                # A preceding statement can raise before the candidate call is reached.
                if len(statement.body) == 1:
                    child = statement.body[0]
                    if isinstance(child, ast.Expr) and isinstance(child.value, ast.Call):
                        yield child.value
            else:
                pending.extend(reversed(statement.body))
        elif isinstance(statement, ast.Expr):
            call = statement.value
            if isinstance(call, ast.Await):
                call = call.value
            if not isinstance(call, ast.Call):
                continue
            if ast.unparse(call.func) in ('pytest.skip', 'pytest.xfail', 'pytest.fail', 'self.skipTest'):
                break
            if _assertion_call(call):
                yield call
                continue
            target = call.func
            helper = None
            if isinstance(target, ast.Name):
                helper = local.get(target.id) or helpers.get(target.id)
            elif isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name):
                if target.value.id == 'self':
                    helper = helpers.get(target.attr)
                elif target.value.id == 'anyio' and target.attr == 'run' and call.args:
                    if isinstance(call.args[0], ast.Name):
                        helper = local.get(call.args[0].id)
            if helper and not helper.name.startswith('test_'):
                parameters = helper.args.posonlyargs + helper.args.args + helper.args.kwonlyargs
                if any(arg.arg != 'self' for arg in parameters):
                    continue
                if isinstance(helper, ast.FunctionDef) or isinstance(statement.value, ast.Await) or getattr(target, 'attr', '') == 'run':
                    yield from _observations(helper, helpers, seen)


def _source_location(node, locations, root, test):
    """Resolve only explicit, repository-contained paths derived from this test."""
    if isinstance(node, ast.Name):
        return locations.get(node.id)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        prefix = _source_location(node.left, locations, root, test)
        if prefix and isinstance(node.right, ast.Constant) and isinstance(node.right.value, str):
            result = (prefix / node.right.value).resolve()
            if result.is_relative_to(root):
                return result
    if isinstance(node, ast.Subscript) and ast.unparse(node) == 'Path(__file__).resolve().parents[1]':
        # A nested test directory resolves its own parent, never a guessed root module.
        base = test.resolve().parent.parent
        if base.is_relative_to(root) and project_root(str(test)) == str(root):
            return base
    return None


def _import_bases(root, test, statements):
    """Recognise explicit search path additions in Python import order."""
    directories = [root]
    locations = {}
    for statement in statements:
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            target = statement.targets[0]
            if isinstance(target, ast.Name):
                locations[target.id] = _source_location(statement.value, locations, root, test)
        if not isinstance(statement, ast.Expr) or not isinstance(statement.value, ast.Call):
            continue
        call = statement.value
        target = ast.unparse(call.func)
        if target == 'sys.path.insert' and len(call.args) == 2 and ast.unparse(call.args[0]) == '0':
            argument = call.args[1]
        elif target == 'monkeypatch.syspath_prepend' and len(call.args) == 1:
            argument = call.args[0]
        else:
            continue
        if isinstance(argument, ast.Call) and ast.unparse(argument.func) == 'str' and len(argument.args) == 1:
            candidate = _source_location(argument.args[0], locations, root, test)
            if candidate and candidate.is_dir():
                directories.insert(0, candidate)
    return directories


def _imports(root, test, statements):
    """Resolve ordinary imports against the project or the explicit relative package."""
    bindings = {}
    directories = _import_bases(root, test, statements)
    for item in statements:
        if not isinstance(item, (ast.Import, ast.ImportFrom)):
            continue
        bases = directories
        if isinstance(item, ast.ImportFrom) and item.level:
            base = test.parent
            for _ in range(item.level - 1):
                base = base.parent
            bases = [base]
        for alias in item.names:
            if isinstance(item, ast.Import):
                module = alias.name
                binding = alias.asname or module
                symbol = ''
            else:
                module = item.module or ''
                binding = alias.asname or alias.name
                symbol = alias.name
            for base in bases:
                path = base.joinpath(*module.split('.'))
                candidate = path / '__init__.py' if not module else path.with_suffix('.py')
                if symbol and (path / (symbol + '.py')).is_file():
                    candidate, symbol = path / (symbol + '.py'), ''
                if not candidate.is_file() or not candidate.is_relative_to(root):
                    continue
                if binding in bindings and bindings[binding] != (candidate, symbol):
                    bindings[binding] = None
                else:
                    bindings[binding] = (candidate, symbol)
                break
    return bindings


def _loaded_modules(root, path, statements):
    """Recognise an explicit importlib loader sequence without executing inspected code."""
    locations, specs, pending, loaded = {}, {}, {}, {}
    utility = False
    for statement in statements:
        if isinstance(statement, ast.Import):
            if any(alias.name == 'importlib.util' and not alias.asname for alias in statement.names):
                utility = True
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            target = statement.targets[0]
            if not isinstance(target, ast.Name):
                continue
            name, value = target.id, statement.value
            locations[name] = _source_location(value, locations, root, path)
            specs.pop(name, None)
            pending.pop(name, None)
            loaded.pop(name, None)
            if name == 'importlib':
                utility = False
            if not utility or not isinstance(value, ast.Call) or value.keywords:
                continue
            call = ast.unparse(value.func)
            if (call == 'importlib.util.spec_from_file_location' and len(value.args) == 2
                    and isinstance(value.args[0], ast.Constant) and isinstance(value.args[0].value, str)):
                source = _source_location(value.args[1], locations, root, path)
                if source and source.suffix == '.py' and source.is_file():
                    specs[name] = source
            if (call == 'importlib.util.module_from_spec' and len(value.args) == 1
                    and isinstance(value.args[0], ast.Name) and value.args[0].id in specs):
                spec = value.args[0].id
                pending[name] = (spec, specs[spec])
        if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
            call = statement.value
            if len(call.args) == 1 and isinstance(call.args[0], ast.Name) and not call.keywords:
                name = call.args[0].id
                if name in pending:
                    spec, source = pending[name]
                    if specs.get(spec) == source and ast.unparse(call.func) == spec + '.loader.exec_module':
                        loaded[name] = (source, '')
    return loaded


def _test_bindings(root, path, tree, test, helpers, observations):
    """Resolve fixtures that explicitly return imported modules to the calling test."""
    parameters = test.args.posonlyargs + test.args.args + test.args.kwonlyargs
    fixtures = []
    for arg in parameters:
        fixture = helpers.get(arg.arg)
        if fixture and any(ast.unparse(d).startswith('pytest.fixture') for d in fixture.decorator_list):
            fixtures.append(fixture)
    statements = [item for fixture in fixtures for item in fixture.body]
    bindings = _imports(root, path, tree.body + statements + test.body + observations)
    bindings.update(_loaded_modules(root, path, tree.body + test.body))
    for arg in parameters:
        bindings.pop(arg.arg, None)
    for fixture in fixtures:
        if fixture.body and isinstance(fixture.body[-1], ast.Return):
            result = fixture.body[-1].value
            if isinstance(result, ast.Name) and result.id in bindings:
                bindings[fixture.name] = bindings[result.id]
    return bindings


def _calls(value, bindings):
    """Find qualified calls within an observed expression, excluding deferred branches."""
    if isinstance(value, ast.BoolOp):
        yield from _calls(value.values[0], bindings)
        return
    if isinstance(value, (ast.Lambda, ast.IfExp, ast.GeneratorExp, ast.comprehension)):
        return
    if isinstance(value, ast.Call):
        target = ast.unparse(value.func)
        for binding, identity in bindings.items():
            if identity and (target == binding or target.startswith(binding + '.')):
                path, prefix = identity
                suffix = target[len(binding):].lstrip('.')
                name = '.'.join(part for part in (prefix, suffix) if part)
                if name:
                    yield path, name
    for child in ast.iter_child_nodes(value):
        yield from _calls(child, bindings)


def _python_coverage(root, path, tree):
    """Attribute direct observations and single-assignment results to the imported subject."""
    for _, test, helpers in _python_nodes(tree):
        observations = list(_observations(test, helpers))
        bindings = _test_bindings(root, path, tree, test, helpers, observations)
        values = {}
        for node in observations:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Name):
                        bindings.pop(target.id, None)
                        values[target.id] = set(_calls(node.value, bindings)) if node.value else set()
                        if isinstance(node.value, ast.Call):
                            for candidate, symbol in values[target.id]:
                                if symbol.rsplit('.', 1)[-1][:1].isupper():
                                    bindings[target.id] = (candidate, symbol)
                continue
            if isinstance(node, (ast.Assert, ast.Call)):
                yield from _calls(node, bindings)
                for child in ast.walk(node):
                    if isinstance(child, ast.Name):
                        yield from values.get(child.id, ())


def _node_scopes(code):
    """Recognise direct registrations in the module or active suite callbacks."""
    suite = re.compile(r'(?:^|[;\n])\s*(?:describe|suite)\s*\(\s*,\s*'
                       r'(?:async\s+)?(?:\(\s*\)\s*=>|function\s*\(\s*\))\s*$')
    stack = [(True, [])]
    start = 0
    for token in re.finditer(r'[{}]|\b(?:it|test)\s*\(', code):
        prefix = code[start:token.start()]
        if token.group() == '{':
            stack[-1][1].append(prefix)
            stack.append((stack[-1][0] and bool(suite.search(prefix)), []))
            start = token.end()
        elif token.group() == '}':
            if len(stack) > 1:
                stack.pop()
            start = token.end()
        elif stack[-1][0] and re.search(r'(?:^|[;\n])\s*$', prefix):
            yield token.start(), ' '.join(part for _, parts in stack[1:] for part in parts) + prefix


def _node_call_end(body, opening):
    """Locate a call's own closing parenthesis in a masked callback."""
    depth = 0
    for token in re.finditer(r'[()]', body[opening:]):
        depth += 1 if token.group() == '(' else -1
        if not depth:
            return opening + token.end()
    return len(body)


def _node_tests(src, registrations=None):
    """Select callable test bodies outside comments, literal examples and disabled cases."""
    if registrations is None:
        code = _JS_TOKEN.sub(lambda token: token.group() if token.group()[:1] not in ('/', '"', "'", '`')
                             else ' ' * len(token.group()), src)
        registrations = dict(_node_scopes(code))
    for match in TEST_METHOD['ts'].finditer(src):
        start = match.start()
        if start not in registrations:
            continue
        header = src[start:].split('=>', 1)[0].split('function', 1)[0]
        if re.search(r'\b(skip|todo)\s*:\s*(?!false\b)', header):
            continue
        body = _node_body(src, start)
        if re.search(r'\b(?:if|while|for|switch)\s*\(|\b(?:return|throw|function)\b|'
                     r'&&|\|\||\?(?!\.)|\bassert\.fail\s*\(', body):
            continue
        # A deferred callback is not evidence merely because its body contains
        # an assertion. Only these recognised throw matchers invoke a callback.
        direct = re.sub(r'\bassert\.(?:throws|doesNotThrow)\s*\(\s*\(\s*\)\s*=>',
                        '', body)
        for callback in re.finditer(r'\bexpect\s*\(\s*\(\s*\)\s*=>', direct):
            end = _node_call_end(direct, direct.index('(', callback.start()))
            if re.match(r'\s*\.\s*(?:not\s*\.\s*)?toThrow\s*\(', direct[end:]):
                direct = direct[:callback.end()-2] + '  ' + direct[callback.end():]
        if '=>' in direct:
            continue
        yield start, body


def _node_source(path, specifier, root):
    """Resolve a relative import to a single local file without guessing a build layout.

    TypeScript tests can reference a corresponding source through its emitted
    JavaScript name. Explicit JavaScript and TypeScript candidates competing for
    the same import make attribution ambiguous, even if a loader prefers one.
    """
    if not specifier.startswith(('./', '../')) or '\\' in specifier:
        return None
    location = path.parent / specifier
    suffix = location.suffix
    if path.suffix in ('.ts', '.tsx') and suffix in ('', '.js'):
        stem = location.with_suffix('') if suffix else location
        candidates = [stem.with_name(stem.name + ext) for ext in ('.ts', '.tsx', '.js', '.jsx')]
        if not suffix and (location.exists() or location.is_symlink()):
            return None
    else:
        candidates = [location]
    present = [candidate for candidate in candidates if candidate.exists() or candidate.is_symlink()]
    if len(present) != 1 or not present[0].is_file() or present[0].is_symlink():
        return None
    source = present[0].resolve()
    if not source.is_relative_to(root) or is_test_path(str(source)):
        return None
    if not suffix and source.suffix not in ('.ts', '.tsx'):
        return None
    if suffix == '.js' and source.suffix not in ('.js', '.ts', '.tsx'):
        return None
    return source


def _node_shadowed(body, alias):
    """Reject ambiguous local declarations, parameter bindings and reassignment."""
    name = re.escape(alias)
    return bool(re.search(rf'\b(?:const|var|let|function|class)\s+{name}\b|'
                          rf'\b(?:const|var|let)\s*[{{\[][^}}\]]*\b{name}\b|'
                          rf'(?<![.\w]){name}\s*=(?!=|>)|'
                          rf'\b{name}\s*=>|\([^()]*\b{name}\b[^()]*\)\s*=>', body))


def _node_observed(body, alias, vitest, scope):
    """Only credit results asserted directly, or in a single subsequent assertion."""
    call = rf'(?<![.\w]){re.escape(alias)}\s*\('
    assertion = r'\bassert\.\w+\s*\('
    if _node_shadowed(scope + ' ' + body, 'assert'):
        assertion = r'(?!)'
    match = r'\)\s*\.\s*(?:not\s*\.\s*)?to(?:Be|Equal|StrictEqual|Throw|MatchObject|Contain|HaveProperty)\s*\('
    for observed in re.finditer(assertion, body):
        end = _node_call_end(body, observed.end() - 1)
        if re.search(call, body[observed.end():end]):
            return True
    if vitest:
        for observed in re.finditer(rf'(?<![.\w])expect\s*\(\s*(?:await\s+|\(\s*\)\s*=>\s*)?{call}', body):
            end = _node_call_end(body, body.index('(', observed.start()))
            if re.match(match, body[end-1:]):
                return True
    for assignment in re.finditer(rf'\bconst\s+(\w+)\s*=\s*(?:await\s+)?{call}', body):
        result = assignment[1]
        following = body[assignment.end():]
        if _node_shadowed(following, result):
            continue
        for observed in re.finditer(assertion, following):
            end = _node_call_end(following, observed.end() - 1)
            if re.search(rf'\b{result}\b', following[observed.end():end]):
                return True
        if vitest and re.search(rf'\bexpect\s*\(\s*{result}\s*{match}', following):
            return True
    return False


def _node_coverage(path, src):
    """Recognise named ES module imports observed by an assertion in the same callback."""
    imports = re.compile(r"""(?m)^[ \t]*(?:import|const)\s*\{([^}]+)\}\s*(?:from\s*|=\s*require\(\s*)['"]([.][^'"]+)['"]""")
    code = _JS_TOKEN.sub(lambda token: ' ' * len(token.group()) if token.group()[:1] in ('/', '"', "'", '`')
                         else token.group(), src)
    root = project_root(str(path))
    if not root:
        return
    root = Path(root).resolve()
    vitest = any('expect' in [item.strip() for item in match[1].split(',')]
                 and code[match.start():match.end()].strip().startswith('import')
                 for match in re.finditer(r"""(?m)^[ \t]*import\s*\{([^}]+)\}\s*from\s*['"]vitest['"]""", src))
    # Only the React server renderer invokes the component supplied to createElement.
    # A standalone element, a local wrapper or a shadowed import proves no render.
    react = all(any(name in [item.strip() for item in match[1].split(',')]
                    and code[match.start():match.end()].strip().startswith('import')
                    for match in re.finditer(r"""(?m)^[ \t]*import\s*\{([^}]+)\}\s*from\s*['"]"""
                                             + module + r"""['"]""", src))
                for name, module in (('createElement', 'react'), ('renderToStaticMarkup', 'react-dom/server')))
    bindings = {}
    for match in imports.finditer(src):
        if not code[match.start():match.end()].strip().startswith(('import', 'const')):
            continue
        module = _node_source(path, match[2], root)
        for item in match[1].split(','):
            parts = re.split(r'\s+as\s+|\s*:\s*', item.strip())
            symbol, alias = parts[0], parts[-1]
            if len(parts) > 2 or not symbol.isidentifier() or not alias.isidentifier():
                continue
            bindings[alias] = (module, symbol) if module and alias not in bindings else None
    scopes = dict(_node_scopes(code))
    for start, body in _node_tests(src, scopes):
        callback = src[start:].split('=>', 1)[0]
        if 'function' in callback:
            if not re.match(r'^function\s*\(\s*\)', callback[callback.index('function'):]):
                continue
        elif not re.search(r'\(\s*\)\s*$', callback):
            continue
        context = scopes[start] + ' ' + body
        expect = vitest and not _node_shadowed(context, 'expect')
        for alias, identity in bindings.items():
            if identity and not _node_shadowed(context, alias) and _node_observed(body, alias, expect, scopes[start]):
                yield identity
            elif (identity and react and expect and not _node_shadowed(context, alias)
                  and not any(_node_shadowed(context, name) for name in ('createElement', 'renderToStaticMarkup'))):
                markup = _node_body(src, start, mark_strings=True)
                for mount in re.finditer(r'\bconst\s+(\w+)\s*=\s*renderToStaticMarkup\s*\(\s*createElement\s*\(\s*'
                                         + re.escape(alias) + r'\s*[,)]', markup):
                    result = mount[1]
                    inner = _node_call_end(markup, markup.index('(', markup.index('createElement', mount.start())))
                    closing = re.match(r'\s*\)\s*;', markup[inner:])
                    if not closing:
                        continue
                    rest = markup[inner + closing.end():]
                    # Require an actual nonempty literal from the rendered markup.
                    if (not _node_shadowed(rest, result)
                            and re.search(r'(?<![.\w])expect\s*\(\s*' + re.escape(result)
                                          + r'\s*\)\s*\.\s*toContain\s*\(\s*\x00\s*\)', rest)):
                        yield identity
                        break


def _coverage_index(root):
    """Build the static index once per scan, never importing or executing a test."""
    if root not in _INDEX:
        index = {}
        for name, src in _test_files(str(root)).items():
            path = Path(name)
            if path.suffix == '.py':
                try:
                    tree = ast.parse(src)
                except SyntaxError:
                    continue
                calls = _python_coverage(root, path, tree)
            elif _LANG.get(path.suffix) == 'ts':
                calls = _node_coverage(path, src)
            else:
                continue
            for target, symbol in calls:
                index.setdefault(target, {}).setdefault(symbol, set()).add(name)
        _INDEX[root] = index
    return _INDEX[root]


def _record_path(root, relative):
    """Reject alternate spellings, escapes and symlink substitutions."""
    path = root / relative
    if (not path.is_relative_to(root) or '..' in path.parts or not path.is_file() or path.resolve() != path
            or path.relative_to(root).as_posix() != relative):
        raise ValueError(f'Invalid evidence path {relative!r}')
    return path


def _evidence_assertions(path, node, source):
    """Locate a unique active node and the assertions it actually invokes."""
    if path.suffix == '.py':
        tree = ast.parse(source)
        tests = [(function, helpers) for name, function, helpers in _python_nodes(tree) if name == node]
        if len(tests) == 1:
            function, helpers = tests[0]
            return [ast.unparse(item) for item in _observations(function, helpers)
                    if isinstance(item, ast.Assert) or isinstance(item, ast.Call) and _assertion_call(item)]
    elif _LANG.get(path.suffix) == 'ts':
        titles = [m for m in re.finditer(r"""(?m)^\s*(?:it|test)\s*\(\s*(['"])([^'"]+)\1""", source)
                  if m[2] == node]
        if len(titles) == 1:
            for start, body in _node_tests(source):
                if start == titles[0].start() + len(titles[0].group()) - len(titles[0].group().lstrip()):
                    return [line.strip() for line in body.splitlines() if re.match(r'^\s*assert\.\w+\(', line)]
    raise ValueError(f'Unknown or ambiguous evidence node {path}::{node}')


def _source_elements(path, src):
    """Use the shared JavaScript declaration recogniser for CommonJS sources."""
    if Path(path).suffix.lower() != '.cjs':
        return doc_check.public_elements(str(path))
    declarations = []
    doc_check.check_cfamily(str(path), src, 'ts', declarations)
    return declarations


def _evidence_roots(root):
    """Find the repository manifest even when a nested package has its own build descriptor."""
    for directory in (root, *root.parents):
        manifest = directory / 'ci/test-evidence.json'
        if manifest.is_file() or manifest.is_symlink():
            yield directory


def _observed_inputs(function, observations, anchor, bindings):
    """Follow assigned values, context bindings and explicit output or argument effects."""
    needed = {node.id for node in ast.walk(anchor) if isinstance(node, ast.Name)}
    selected = [anchor]
    end = (anchor.lineno, anchor.col_offset)
    before = [item for item in observations if (item.lineno, item.col_offset) < end]
    before.extend(item for item in function.body if isinstance(item, ast.Expr)
                  and isinstance(item.value, ast.Call) and (item.lineno, item.col_offset) < end)
    for context in ast.walk(function):
        if isinstance(context, ast.With):
            before.extend(item for item in context.body if isinstance(item, ast.Expr)
                          and isinstance(item.value, ast.Call) and (item.lineno, item.col_offset) < end)
            for item in context.items:
                if isinstance(item.optional_vars, ast.Name):
                    manager = item.context_expr
                    if isinstance(manager, ast.Call) and ast.unparse(manager.func) == 'pytest.raises':
                        # Only the single reached invocation can supply the observed exception.
                        if len(context.items) != 1 or len(context.body) != 1 or not manager.args:
                            continue
                        statement = context.body[0]
                        if not isinstance(statement, ast.Expr) or not isinstance(statement.value, ast.Call):
                            continue
                        call = statement.value
                        if call not in observations or not isinstance(anchor, ast.Assert):
                            continue
                        observed = {item.optional_vars.id + '.value', item.optional_vars.id + '.code'}
                        if not any(isinstance(value, ast.Attribute) and ast.unparse(value) in observed
                                   for value in ast.walk(anchor.test)):
                            continue
                        direct = ast.Call(func=call.func, args=[], keywords=[])
                        if not any(_calls(direct, bindings)):
                            continue
                        manager = direct
                    before.append(ast.copy_location(ast.Assign(targets=[item.optional_vars],
                                                               value=manager), context))
    capture = 'capsys.readouterr(' in ast.unparse(anchor)
    for item in sorted(before, key=lambda node: (node.lineno, node.col_offset), reverse=True):
        if isinstance(item, (ast.Assign, ast.AnnAssign)):
            targets = item.targets if isinstance(item, ast.Assign) else [item.target]
            assigned = {name.id for target in targets for name in ast.walk(target)
                        if isinstance(name, ast.Name) and isinstance(name.ctx, ast.Store)}
            if not assigned & needed:
                if not isinstance(item.value, ast.Call) or not any(_calls(item.value, bindings)):
                    continue
                arguments = {node.id for arg in item.value.args for node in ast.walk(arg)
                             if isinstance(node, ast.Name)}
                if not arguments & needed:
                    continue
            needed -= assigned
        elif isinstance(item, ast.Expr):
            arguments = {node.id for arg in item.value.args for node in ast.walk(arg)
                         if isinstance(node, ast.Name)}
            if not arguments & needed:
                if not capture or not any(_calls(item.value, bindings)):
                    continue
                capture = False
        else:
            continue
        selected.append(item)
        if item.value is not None:
            needed.update(node.id for node in ast.walk(item.value) if isinstance(node, ast.Name))
            if 'capsys.readouterr(' in ast.unparse(item.value):
                capture = True
    return selected


def _protocol_signature(source, symbol, tree, anchor, bindings):
    """Match only an asserted signature of the exact imported Protocol member."""
    if not symbol or symbol.count('.') != 1 or not isinstance(anchor, ast.Assert):
        return False
    if (not isinstance(anchor.test, ast.Compare) or len(anchor.test.ops) != 1
            or not isinstance(anchor.test.ops[0], ast.Eq)
            or ast.dump(anchor.test.left) == ast.dump(anchor.test.comparators[0])):
        return False
    owner, method = symbol.split('.')
    target = ast.parse(source.read_text())
    if not any(isinstance(item, ast.ImportFrom) and item.module == 'typing'
               and any(name.name == 'Protocol' and not name.asname for name in item.names)
               for item in target.body):
        return False
    if not any(isinstance(item, ast.ClassDef) and item.name == owner
               and any(isinstance(base, ast.Name) and base.id == 'Protocol' for base in item.bases)
               and any(isinstance(fn, ast.FunctionDef) and fn.name == method for fn in item.body)
               for item in target.body):
        return False
    imports = [item for item in tree.body if isinstance(item, (ast.Import, ast.ImportFrom))
               and any((name.asname or name.name) == 'signature' for name in item.names)]
    if (len(imports) != 1 or not isinstance(imports[0], ast.ImportFrom) or imports[0].module != 'inspect'
            or not any(name.name == 'signature' and not name.asname for name in imports[0].names)):
        return False
    if any((isinstance(item, ast.arg) and item.arg == 'signature')
           or (isinstance(item, (ast.Import, ast.ImportFrom)) and item is not imports[0]
               and any((name.asname or name.name) == 'signature' for name in item.names))
           or (isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and item.name == 'signature')
           for item in ast.walk(tree)):
        return False
    qualified = set()
    if bindings.get(owner) == (source, owner):
        qualified.add(symbol)
    if bindings.get(source.stem) == (source, ''):
        qualified.add(source.stem + '.' + symbol)
    for value in (anchor.test.left, *anchor.test.comparators):
        if isinstance(value, ast.Call) and ast.unparse(value.func).endswith('.parameters.keys') and not value.args:
            value = value.func.value
        if isinstance(value, ast.Attribute) and value.attr == 'parameters':
            value = value.value
        if (isinstance(value, ast.Call) and ast.unparse(value.func) == 'signature'
                and len(value.args) == 1 and ast.unparse(value.args[0]) in qualified):
            return True
    return False


def _module_initialization(source, test, node, text, contract):
    """Bind an explicit side-effect module to an observed, awaited import in one active test."""
    code = _JS_TOKEN.sub(lambda token: ' ' * len(token.group()) if token.group()[:1] in ('/', '"', "'", '`')
                         else token.group(), text)
    imports = re.finditer(r"""(?m)^import\s+assert\s+from\s+['"]node:assert/strict['"]""", text)
    if not any(code[match.start():match.end()].startswith('import') for match in imports):
        return False
    for start, body in _node_tests(text):
        title = re.match(r"""test\s*\(\s*(['"])([^'"]+)\1\s*,\s*async\s*\(""", text[start:])
        if not title or title[2] != node or _node_shadowed(body, 'assert'):
            continue
        # The masked callback excludes comments and quoted fake imports. The raw
        # specifier must be the one literal argument of this same awaited import.
        if len(re.findall(r'\bawait\s+import\s*\(\s*\)\s*;', body)) != 1:
            return False
        end = _node_call_end(text, text.index('(', start))
        raw = text[start:end]
        matches = list(re.finditer(r"""\bawait\s+import\s*\(\s*(['"])([.][^'"]+)\1\s*\)\s*;""", raw))
        if len(matches) != 1 or _node_source(test, matches[0][2], Path(project_root(str(test)))) != source:
            return False
        effect = re.search(r'\bawait\s+import\s*\(\s*\)\s*;', body)
        # Require a post-initialization observable, not an asserted constant.
        if not re.fullmatch(r'assert\.equal\(\w+\.children\.length,\s*[1-9]\d*\);', contract):
            return False
        return contract in (line.strip() for line in body[effect.end():].splitlines())
    return False


def _source_binding(root, source, test, node, text, contract, symbol=None):
    """Require a path or import referenced by actual observations, never a comment or test name."""
    if test.suffix != '.py':
        if symbol == '@module':
            return _module_initialization(source, test, node, text, contract)
        return any(target == source for target, _ in _node_coverage(test, text))
    tree = ast.parse(text)
    locations = {}
    for statement in tree.body:
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            target = statement.targets[0]
            if isinstance(target, ast.Name):
                locations[target.id] = _source_location(statement.value, locations, root, test)
    for name, function, helpers in _python_nodes(tree):
        if name != node:
            continue
        observations = list(_observations(function, helpers))
        bindings = _test_bindings(root, test, tree, function, helpers, observations)
        # The repository manifest may name a test in a nested build. Its imports
        # must resolve inside that build, without guessing a same-named root file.
        project = project_root(str(test))
        if project and Path(project) != root and Path(project).is_relative_to(root):
            nested = _test_bindings(Path(project), test, tree, function, helpers, observations)
            for alias, identity in nested.items():
                if alias not in bindings:
                    bindings[alias] = identity
                elif bindings[alias] != identity:
                    bindings[alias] = None
        anchors = [item for item in observations if isinstance(item, (ast.Assert, ast.Call))
                   and ast.unparse(item) == contract]
        if len(anchors) != 1:
            return False
        anchor = anchors[0]
        selected = _observed_inputs(function, observations, anchor, bindings)
        for item in observations:
            if isinstance(item, (ast.Assign, ast.AnnAssign)) and item.lineno <= anchor.lineno:
                targets = item.targets if isinstance(item, ast.Assign) else [item.target]
                for target in targets:
                    if isinstance(target, ast.Name):
                        bindings.pop(target.id, None)
        if (symbol and '.' in symbol and not any(isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store)
                                               and item.id == 'signature' for item in ast.walk(tree))
                and _protocol_signature(source, symbol, tree, anchor, bindings)):
            return True
        observations = selected
        inspected = set()
        for observation in observations:
            call = observation.value if isinstance(observation, ast.Expr) else observation
            if isinstance(call, ast.Call) and ast.unparse(call.func) in ('print', 'repr', 'str', 'logging.info'):
                continue
            if any(target == source for target, _ in _calls(observation, bindings)):
                return True
            for child in ast.walk(observation):
                if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load):
                    location = locations.get(child.id)
                    if location == source:
                        return True
                    if (location and location.name == source.name and location.is_file()
                            and location.parent.name == source.parent.name
                            and location.parent.parent.parent == source.parent.parent.parent
                            and location.read_bytes() == source.read_bytes()):
                        return True
                if isinstance(child, ast.Call):
                    if isinstance(child.func, ast.Name):
                        helper = helpers.get(child.func.id)
                        if helper and helper not in inspected and not helper.name.startswith('test_'):
                            inspected.add(helper)
                            for statement in helper.body:
                                if isinstance(statement, (ast.Assign, ast.Expr, ast.Return)):
                                    observations.append(statement)
                                if isinstance(statement, (ast.Raise, ast.Return)):
                                    break
                    for arg in child.args:
                        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                            if arg.value == source.relative_to(root).as_posix() or arg.value == source.name:
                                return True
    return False


def _records(root):
    """Validate all explicit source and test identities before granting any static credit."""
    if root in _SCAN_RECORDS:
        return _SCAN_RECORDS[root]
    path = root / 'ci/test-evidence.json'
    if not path.exists() and not path.is_symlink():
        return {}
    if path.resolve() != path or path.is_symlink():
        raise ValueError('Unsafe evidence manifest path')
    records = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(records, list):
        raise ValueError('Expected an evidence record array')
    result = {}
    seen = set()
    for row in records:
        if (not isinstance(row, dict) or set(row) != {'source', 'sha256', 'symbol', 'node', 'test_sha256', 'contract'}
                or any(not isinstance(value, str) or not value.strip() for value in row.values())):
            raise ValueError('Invalid evidence record')
        source = _record_path(root, row['source'])
        test_path, sep, node = row['node'].partition('::')
        test = _record_path(root, test_path)
        if not sep or not node or not is_test_path(str(test)) or is_test_path(str(source)) or generated(str(source)):
            raise ValueError(f'Invalid evidence subject or node {row["node"]}')
        symbol = row['symbol']
        identity = (source, symbol, row['node'])
        if identity in seen:
            raise ValueError(f'Duplicate evidence for {identity}')
        seen.add(identity)
        source_bytes, test_bytes = source.read_bytes(), test.read_bytes()
        if (hashlib.sha256(source_bytes).hexdigest() != row['sha256']
                or hashlib.sha256(test_bytes).hexdigest() != row['test_sha256']):
            raise ValueError(f'Stale evidence for {identity}')
        lang = _LANG.get(source.suffix)
        elements = [item for item in _source_elements(source, source_bytes.decode()) if testable(item, lang)]
        names = _qualified_symbols(source, elements)
        if symbol == '@integration':
            if lang not in BOUNDARY or not BOUNDARY[lang].search(source_bytes.decode()):
                raise ValueError(f'No integration boundary for {identity}')
        elif symbol == '@module':
            if elements:
                raise ValueError(f'Use explicit symbols for {identity}')
        elif symbol not in {names[item[2]] for item in elements}:
            raise ValueError(f'Unknown evidence symbol {identity}')
        text = test_bytes.decode()
        assertions = _evidence_assertions(test, node, text)
        if assertions.count(row['contract']) != 1:
            raise ValueError(f'Missing or ambiguous observation for {identity}')
        if not _source_binding(root, source, test, node, text, row['contract'], symbol):
            raise ValueError(f'Missing module reference for {identity}')
        result.setdefault(source, {}).setdefault(symbol, set()).add(str(test))
    return result


def check_production(path, ranges=None, root=None):
    """Check production symbols and boundaries for static test presence.

    Args:
        path: Source file to inspect.
        ranges: Optional inclusive edited line ranges.
        root: Project root override, otherwise the nearest descriptor.
    Returns:
        Findings for in-scope declarations and integration boundaries.
    Raises:
        ValueError: Invalid or stale explicit evidence.
        OSError: An evidence file could not be read.
    """
    lang = _LANG.get(os.path.splitext(path)[1].lower())
    if not lang or is_test_path(path) or generated(path) or "experiments" in re.split(r"[\\/]", path):
        return []
    root = root or project_root(path)
    if not root:
        return []
    try:
        src = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    in_scope = (lambda ln: True) if ranges is None else (lambda ln: any(a <= ln <= b for a, b in ranges))
    elems = [e for e in _source_elements(path, src) if testable(e, lang) and in_scope(e[2])]
    bmatch = [m for m in BOUNDARY[lang].finditer(src) if in_scope(src.count("\n", 0, m.start()) + 1)] \
        if lang in BOUNDARY else []
    if not elems and not bmatch:
        return []
    root = Path(root).resolve()
    if not _SCANNING:
        _INDEX.pop(root, None)
        _TEST_CACHE.pop(str(root), None)
    target = Path(path).resolve()
    tests = _test_files(str(root))
    expected = expected_test_files(path, lang)
    qualified = _qualified_symbols(target, elems)
    evidence = {}
    for directory in _evidence_roots(root):
        for symbol, paths in _records(directory).get(target, {}).items():
            evidence.setdefault(symbol, set()).update(paths)
    if lang in ('python', 'ts'):
        discovered = _coverage_index(root).get(target, {})
        related = {name: tests[name] for paths in discovered.values() for name in paths}
    else:
        discovered = {}
        related = {name: value for name, value in tests.items() if os.path.basename(name) in expected}
        if lang == 'go':
            related.update({name: value for name, value in tests.items() if Path(name).parent == target.parent})
    for paths in evidence.values():
        for name in paths:
            related[name] = tests.get(name, '')
    rel = os.path.relpath(path, root)
    out = []
    if not related:
        out.append(finding(path, 1, "error", "missing-test-file",
                           f"no test for {rel}: expected {' or '.join(expected[:2])} with tests of its public behaviour",
                           key="testfile"))
    corpus = "\n".join(related.values())
    for kind, name, line, _ in elems:
        name = qualified[line]
        called = name in evidence or name in discovered
        if lang not in ('python', 'ts'):
            called = called or re.search(rf"(?<!\w){re.escape(name)}\s*\(", corpus)
        if not called:                      # with no test file at all, every element is still an obligation
            out.append(finding(path, line, "error", "untested",
                               f"no test calls {kind} '{name}': cover its normal case, a boundary and a failure path",
                               key=f"untested {name}"))
    if bmatch:
        integration = {t: x for t, x in related.items() if INTEGRATION_NAME.search(t) or INTEGRATION_MARK.search(x)}
        if not integration and '@integration' not in evidence:
            line = src.count("\n", 0, bmatch[0].start()) + 1
            what = bmatch[0].group(0).strip().split()[-1].strip("'\";()")[:40]
            out.append(finding(path, line, "error", "missing-integration-test",
                               f"{rel} talks to an external system ({what}) but no integration test exercises it "
                               "against the real thing (Testcontainers, a *IT test, pytest.mark.integration …)",
                               key="integration"))
    return out


TEST_METHOD = {
    "java": re.compile(r"@(Test|ParameterizedTest|RepeatedTest|TestFactory)\b"),
    "kotlin": re.compile(r"@(Test|ParameterizedTest)\b"),
    "python": re.compile(r"^[ \t]*(async[ \t]+)?def[ \t]+test_\w+", re.M),   # [ \t], not \s: never across lines
    "ts": re.compile(r"\b(it|test)\s*\(\s*['\"`]"),
}
ASSERTION = re.compile(r"\bassert|\bverify\s*\(|\bexpect\s*\(|\bfail\s*\(|\.should|pytest\.raises|assertThat|"
                       r"assertThrows|assertEquals|\bthen\s*\(|\.toBe|\.toEqual|\.toThrow|StepVerifier")
DISABLED = re.compile(r"@Disabled\b(\(\s*\))?(?!\s*\()|@Ignore\b(?!\s*\()|pytest\.mark\.skip\b(?!\s*\(\s*reason)|"
                      r"\b(it|test|describe)\.skip\(|\bxit\(|t\.Skip\(\s*\)")
TICKET = re.compile(r"[A-Z][A-Z0-9]+-\d+|#\d+|https?://")


def _python_checks(function):
    """Collect direct assertions and self calls, following explicit local execution once."""
    pending = list(function.body)
    local = {item.name: item for item in function.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))}
    calls = set()
    while pending:
        item = pending.pop()
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        if isinstance(item, ast.Assert) or isinstance(item, ast.Call) and _assertion_call(item):
            return True, calls
        if isinstance(item, ast.Call) and isinstance(item.func, ast.Name):
            helper = local.get(item.func.id)
            if isinstance(helper, ast.FunctionDef):
                pending.extend(local.pop(helper.name).body)
        if isinstance(item, ast.Await) and isinstance(item.value, ast.Call) and isinstance(item.value.func, ast.Name):
            helper = local.get(item.value.func.id)
            if isinstance(helper, ast.AsyncFunctionDef):
                pending.extend(local.pop(helper.name).body)
        if isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute):
            receiver = item.func.value
            if isinstance(receiver, ast.Name) and receiver.id == "self":
                calls.add(item.func.attr)
            if (isinstance(receiver, ast.Name) and receiver.id == "anyio" and item.func.attr == "run"
                    and item.args and isinstance(item.args[0], ast.Name)):
                helper = local.get(item.args[0].id)
                if isinstance(helper, ast.AsyncFunctionDef):
                    pending.extend(local.pop(helper.name).body)
        pending.extend(ast.iter_child_nodes(item))
    return False, calls


def _python_assertions(src):
    """Yield test header lines and assertion status, following direct same-class helpers."""
    tree = ast.parse(src)
    for scope in ast.walk(tree):
        if not isinstance(scope, (ast.Module, ast.ClassDef)):
            continue
        functions = [node for node in scope.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
        checks = {node: _python_checks(node) for node in functions}
        helpers = {node.name for node, (direct, _) in checks.items() if direct} if isinstance(scope, ast.ClassDef) else set()
        for node, (direct, calls) in checks.items():
            if node.name.startswith("test_"):
                yield node.lineno, direct or bool(calls & helpers)


def _assertion_call(call):
    """Recognise assertion calls without counting text in comments or string fixtures."""
    target = call.func
    if isinstance(target, ast.Name):
        return bool(ASSERTION.search(target.id + "("))
    if isinstance(target, ast.Attribute):
        if target.attr in {"raises", "fail"} and isinstance(target.value, ast.Name) and target.value.id == "pytest":
            return True
        return bool(ASSERTION.search("." + target.attr + "("))
    return False


_JS_TOKEN = re.compile(r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`|"""
                       r"//[^\n]*|/\*[\s\S]*?\*/|=>|\bfunction\b|[{}()]")


def _node_body(src, start, *, mark_strings=False):
    """Find a Node test callback block, skipping balanced option objects and quoted delimiters."""
    depth = 0
    callback = None
    for token in _JS_TOKEN.finditer(src, start):
        value = token.group()
        if value in ("=>", "function") and depth == 1 and callback is None:
            callback = token.end()
        if value in ("{", "("):
            depth += 1
        elif value in ("}", ")"):
            depth -= 1
            if depth == 0:
                body = src[callback or start:token.start()]
                # Distinguish an invoked throw assertion from a merely passed callback.
                def mask(match):
                    """Preserve only syntax and an opaque marker for nonempty literals."""
                    value = match.group()
                    if value in ("(", ")", "=>", "function"):
                        return value
                    if mark_strings and value[0] in ("'", '"') and value[1:-1].strip():
                        return '\x00'
                    return " "
                return _JS_TOKEN.sub(mask, body)
    return src[start:]


def blocks(src, starts, lang):
    """Yield (line, body) for each test starting at the given offsets: up to the end of its body."""
    for st in starts:
        if lang == "python":
            m = re.compile(r"^([ \t]*)(async[ \t]+)?def[ \t]", re.M).search(src, st)
            if not m:
                continue
            indent = len(m.group(1))
            lines = src[m.start():].split("\n")
            body = [lines[0]]
            for ln in lines[1:]:
                if ln.strip() and len(ln) - len(ln.lstrip()) <= indent:
                    break
                body.append(ln)
            yield src.count("\n", 0, m.start()) + 1, "\n".join(body)
        elif lang == "ts":
            yield src.count("\n", 0, st) + 1, _node_body(src, st)
        else:
            i = src.find("{", st)
            if i < 0:
                continue
            depth, j = 0, i
            while j < len(src):
                depth += {"{": 1, "}": -1}.get(src[j], 0)
                if depth == 0:
                    break
                j += 1
            yield src.count("\n", 0, st) + 1, src[st:j + 1]


def check_test_file(path):
    """Warnings for one test file: tests that assert nothing, sleep, are disabled without a ticket, or mock their subject."""
    lang = _LANG.get(os.path.splitext(path)[1].lower())
    if not lang:
        return []
    try:
        src = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    out = []
    if lang in TEST_METHOD:
        starts = [m.start() for m in TEST_METHOD[lang].finditer(src)]
        checks = ((line, bool(ASSERTION.search(body))) for line, body in blocks(src, starts, lang))
        if lang == "python":
            try:
                checks = sorted(_python_assertions(src))
            except SyntaxError:
                # The editor hook also checks incomplete source during an edit.
                pass
        for line, has_assertion in checks:
            if not has_assertion:
                out.append(finding(path, line, "warning", "no-assertion",
                                   "this test asserts nothing, so it cannot fail when the behaviour breaks"))
    if lang == "python":
        try:
            # Embedded rule strings and fixture programs are data, not executed tests.
            lines = src.splitlines(keepends=True)
            for item in ast.walk(ast.parse(src)):
                if isinstance(item, ast.Constant) and isinstance(item.value, str):
                    for index in range(item.lineno - 1, item.end_lineno):
                        start = item.col_offset if index == item.lineno - 1 else 0
                        end = item.end_col_offset if index == item.end_lineno - 1 else len(lines[index])
                        fragment = lines[index][start:end]
                        lines[index] = lines[index][:start] + re.sub(r'[^\n]', ' ', fragment) + lines[index][end:]
            src = ''.join(lines)
        except SyntaxError:
            pass
    for m in re.finditer(r"Thread\.sleep\(|time\.sleep\(|\bsleep\(\d|setTimeout\([^)]*\d{3,}\)", src):
        out.append(finding(path, src.count("\n", 0, m.start()) + 1, "warning", "sleep",
                           "a test that sleeps is slow and flaky: inject a clock or wait on a condition"))
    for m in DISABLED.finditer(src):
        ln = src.count("\n", 0, m.start()) + 1
        if not TICKET.search(src.split("\n")[ln - 1]):
            out.append(finding(path, ln, "warning", "disabled",
                               "a disabled test needs a reason and a ticket, e.g. @Disabled(\"PAY-42: flaky until …\")"))
    stem = os.path.splitext(os.path.basename(path))[0]
    subject = re.sub(r"(Test|Tests|IT|IntegrationTest)$", "", stem)
    if lang in ("java", "kotlin") and subject and subject != stem:
        m = re.search(rf"(mock|spy|mockk)\(\s*{re.escape(subject)}(::class)?(\.class)?\s*\)|@(Mock|Spy|MockK)\s+"
                      rf"(private\s+|lateinit\s+var\s+\w+\s*:\s*)?{re.escape(subject)}\b", src)
        if m:
            out.append(finding(path, src.count("\n", 0, m.start()) + 1, "warning", "mocks-subject",
                               f"{stem} mocks {subject}, the class it tests: test the real class and mock its collaborators"))
    return out


def check_path(path):
    """All findings for one file, production or test."""
    return check_test_file(path) if is_test_path(path) else check_production(path)


def main():
    global _SCANNING
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    if sys.argv[1:2] == ["selftest"]:
        return selftest()
    ap = argparse.ArgumentParser(description="Check that code is accompanied by tests.")
    ap.add_argument("paths", nargs="+"); ap.add_argument("--json", action="store_true")
    ap.add_argument("--errors-only", action="store_true")
    a = ap.parse_args()
    _INDEX.clear()
    _TEST_CACHE.clear()
    _SCANNING = True
    try:
        for root in {project_root(path) for path in a.paths} - {None}:
            for directory in _evidence_roots(Path(root)):
                _SCAN_RECORDS[directory] = _records(directory)
        res = [f for p in doc_check.walk(a.paths) if _LANG.get(os.path.splitext(p)[1].lower())
               for f in check_path(p)]
    except (ValueError, SyntaxError, OSError) as exc:
        res = [finding('ci/test-evidence.json', 1, 'error', 'invalid-evidence', str(exc), 'evidence')]
    finally:
        _SCANNING = False
        _SCAN_RECORDS.clear()
    if a.errors_only:
        res = [f for f in res if f["severity"] == "error"]
    if a.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        for f in res:
            print(f"{f['file']}:{f['line']}: {f['severity']} [{f['rule']}] {f['message']}")
        e = sum(f["severity"] == "error" for f in res)
        print(f"\n{e} error(s), {len(res) - e} warning(s)" + ("" if e else " — the code is accompanied by tests"))
    return 1 if any(f["severity"] == "error" for f in res) else 0


# ------------------------------------------------------------------------------------------- selftest
FIX = {
    "jproj/pom.xml": "<project/>",
    "jproj/src/main/java/demo/Calc.java": '''package demo;

/** Arithmetic. */
public class Calc {
    /** @param a a @param b b @return sum */
    public int add(int a, int b) { return a + b; }

    /** @param a a @param b b @return quotient */
    public int divide(int a, int b) { return a / b; }

    /** @return the name */
    public String getName() { return "calc"; }

    @Override
    public String toString() { return "Calc"; }
}
''',
    "jproj/src/main/java/demo/JdbcRepo.java": '''package demo;

import java.sql.Connection;

/** Stores things. */
public class JdbcRepo {
    /** @param id the id */
    public void save(String id) { }
}
''',
    "jproj/src/main/java/demo/Shape.java": '''package demo;

/** A shape. */
public interface Shape {
}
''',
    "jproj/src/test/java/demo/CalcTest.java": '''package demo;

import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;
import static org.mockito.Mockito.mock;

class CalcTest {
    private final Calc calc = new Calc();

    @Test
    void adds() {
        assertEquals(3, calc.add(1, 2));
    }

    @Test
    void logsOnly() throws Exception {
        Thread.sleep(500);
        System.out.println(calc.add(0, 0));
    }

    @Disabled
    @Test
    void later() { assertEquals(1, 1); }

    @Test
    void mocked() {
        Calc c = mock(Calc.class);
        assertEquals(0, c.add(1, 1));
    }
}
''',
    "pproj/pyproject.toml": "[project]\nname='p'\n",
    "pproj/pkg/store.py": '"""Storage."""\nimport sqlite3\n\n\ndef save(x):\n    """Save x."""\n    return x\n\n\n'
                          'def load(x):\n    """Load x."""\n    return x\n',
    "pproj/pkg/util.py": '"""Utilities."""\n\n\ndef helper(x):\n    """Help with x."""\n    return x\n',
    "pproj/tests/test_store.py": "from pkg import store\n\n\ndef test_save():\n    assert store.save(1) == 1\n",
    "pproj/tests/integration/test_store_db.py": "import pytest\nfrom pkg import store\n\n\n@pytest.mark.integration\n"
                                                "def test_load_from_db():\n    assert store.load(2) == 2\n",
    "gproj/go.mod": "module g\n",
    "gproj/money.go": "package g\n\n// Total sums.\nfunc Total(a int) int { return a }\n\n// Half halves.\nfunc Half(a int) int { return a / 2 }\n",
    "gproj/money_test.go": 'package g\n\nimport "testing"\n\nfunc TestTotal(t *testing.T) {\n\tif Total(1) != 1 {\n\t\tt.Fatal("x")\n\t}\n}\n',
    "tproj/package.json": "{}",
    "tproj/src/price.ts": "/** Price. @param a a */\nexport function price(a: number): number { return a; }\n",
    "pproj/tests/test_quality.py": 'from pkg import store\n\n\ndef test_asserts():\n    assert store.save(1) == 1\n\n\n'
                                   'def test_prints_only():\n    print(store.load(2))\n',
    "loose/script.py": '"""A one-off script."""\n\n\ndef run(x):\n    """Run."""\n    return x\n',
}


def selftest():
    import tempfile
    d = tempfile.mkdtemp(prefix="test-check-selftest-")
    for name, text in FIX.items():
        p = os.path.join(d, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(text)
    J = lambda n: os.path.join(d, n)
    rules = lambda fs: {(f["rule"], f["key"]) for f in fs}
    checks = []

    def ok(name, cond):
        checks.append((name, bool(cond)))

    calc = rules(check_production(J("jproj/src/main/java/demo/Calc.java")))
    ok("java: a public method no test calls is an error; tested ones, accessors and overrides are not",
       ("untested", "untested divide") in calc and not {k for _, k in calc} & {"untested add", "untested getName",
                                                                              "untested toString"})
    repo = rules(check_production(J("jproj/src/main/java/demo/JdbcRepo.java")))
    ok("java: no test file is an error, and JDBC code without an integration test is an error",
       ("missing-test-file", "testfile") in repo and ("missing-integration-test", "integration") in repo)
    ok("java: an interface without behaviour needs no test", not check_production(J("jproj/src/main/java/demo/Shape.java")))
    tq = {f["rule"] for f in check_test_file(J("jproj/src/test/java/demo/CalcTest.java"))}
    ok("java tests: no assertion, sleep, unexplained @Disabled and mocking the subject are warnings",
       {"no-assertion", "sleep", "disabled", "mocks-subject"} <= tq)
    st = rules(check_production(J("pproj/pkg/store.py")))
    ok("python: tested functions with an integration test pass", not st)
    ut = rules(check_production(J("pproj/pkg/util.py")))
    ok("python: a module with no test is an error", ("missing-test-file", "testfile") in ut)
    ok("go: tests beside the code count; an exported function none of them calls is an error",
       rules(check_production(J("gproj/money.go"))) == {("untested", "untested Half")})
    ok("typescript: an exported function with no test file is an error",
       ("missing-test-file", "testfile") in rules(check_production(J("tproj/src/price.ts"))))
    pq = check_test_file(J("pproj/tests/test_quality.py"))
    ok("python tests: a test that asserts passes; one that only prints is a warning, on the right line",
       [(f["rule"], f["line"]) for f in pq] == [("no-assertion", 8)])
    ok("code outside any project is not held to the standard", not check_production(J("loose/script.py")))
    scoped = check_production(J("jproj/src/main/java/demo/Calc.java"), ranges=[(5, 6)])
    ok("edit scope: only the edited method counts", not scoped)
    for n, good in checks:
        print(f"  {'pass' if good else 'FAIL'}  {n}")
    bad = sum(1 for _, g in checks if not g)
    print(f"\n{len(checks) - bad} of {len(checks)} checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
