"""
Sanity check the tests in the suite.

To run this, unless you otherwise know what you're doing:

    * install ``uv`` (see its documentation page)
    * run ``uvx nox`` in the root of this repository
"""

from pathlib import Path
import json
import os

from jsonschema.exceptions import ValidationError
from jsonschema.validators import validator_for
import pytest


class _StrictJSONError(ValueError):
    pass


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise _StrictJSONError(f"Duplicate JSON object key: {key!r}")
        result[key] = value
    return result


def _reject_nonstandard_constant(value):
    raise _StrictJSONError(f"Non-standard JSON constant: {value!r}")


def _loads_strict(path):
    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=_reject_duplicate_keys,
        parse_constant=_reject_nonstandard_constant,
    )


ROOT = Path(__file__).parent
VERSIONS = ROOT / "tests"
TEST_SCHEMA_PATH = ROOT / "test-schema.json"
SPECS_PATH = VERSIONS / "specifications.json"
SPECS = _loads_strict(SPECS_PATH)

_SCHEMA = _loads_strict(TEST_SCHEMA_PATH)
Validator = validator_for(_SCHEMA)
Validator.check_schema(_SCHEMA)
VALIDATOR = Validator(_SCHEMA, format_checker=Validator.FORMAT_CHECKER)

SPEC_VALIDATORS = (
    {
        name: validator_for({"$schema": dialect}, default=None)
        for name, dialect in SPECS.items()
        if isinstance(dialect, str)
    }
    if isinstance(SPECS, dict)
    else {}
)


def test_format_checkers_are_available():
    assert "uri" in VALIDATOR.format_checker.checkers


@pytest.mark.parametrize(
    "test_path",
    sorted(VERSIONS.glob("*/**/*.json")),
    ids=lambda path: path.relative_to(VERSIONS).as_posix(),
)
def test_tests_are_valid(test_path):
    try:
        test = _loads_strict(test_path)
    except (json.JSONDecodeError, _StrictJSONError) as error:
        pytest.fail(f"{test_path} contains invalid JSON: {error}")

    VALIDATOR.validate(test)

    expected_schema = Path(
        os.path.relpath(TEST_SCHEMA_PATH, test_path.parent),
    ).as_posix()
    assert test["$schema"] == expected_schema

    spec_name = test_path.relative_to(VERSIONS).parts[0]
    spec_validator = SPEC_VALIDATORS.get(spec_name)
    if spec_name.startswith("json-schema-"):
        assert spec_validator is not None, (
            f"Unrecognized JSON Schema dialect for {spec_name}"
        )
    if spec_validator is not None:
        for schema in test["registry"].values():
            spec_validator.check_schema(schema)


def test_specifications_json_is_valid():
    assert isinstance(SPECS, dict)
    assert SPECS

    directories = {
        version.name for version in VERSIONS.iterdir() if version.is_dir()
    }
    assert directories == SPECS.keys()
    assert len(set(SPECS.values())) == len(SPECS)

    for dialect_id in SPECS.values():
        assert isinstance(dialect_id, str)
        VALIDATOR.format_checker.check(dialect_id, "uri")


def test_no_stray_files_in_tests_directory():
    top_level_files = {
        path for path in VERSIONS.iterdir() if not path.is_dir()
    }
    assert top_level_files == {SPECS_PATH}

    non_json = [
        path
        for version in VERSIONS.iterdir()
        if version.is_dir()
        for path in version.rglob("*")
        if path.is_file() and path.suffix != ".json"
    ]
    assert non_json == []


def test_optional_subdirectories_are_well_formed():
    allowed_levels = {"should", "may"}

    for version in VERSIONS.iterdir():
        if not version.is_dir():
            continue

        subdirs = [path for path in version.iterdir() if path.is_dir()]
        assert {path.name for path in subdirs} <= {"optional"}

        optional_dir = version / "optional"
        if not optional_dir.exists():
            continue

        entries = list(optional_dir.iterdir())
        assert entries
        assert all(entry.is_dir() for entry in entries)
        assert {entry.name for entry in entries} <= allowed_levels

        for level_dir in entries:
            level_entries = list(level_dir.iterdir())
            assert level_entries
            assert all(entry.is_file() for entry in level_entries)


def _document(*tests, registry=None):
    return {
        "$schema": "../../test-schema.json",
        "registry": {} if registry is None else registry,
        "tests": list(tests),
    }


def _assert_invalid(document):
    with pytest.raises(ValidationError):
        VALIDATOR.validate(document)


class TestTestSchema:
    def test_missing_registry(self):
        _assert_invalid(
            {
                "$schema": "../../test-schema.json",
                "tests": [{"ref": "http://example.com/", "target": {}}],
            }
        )

    def test_relative_registry_key(self):
        _assert_invalid(
            _document(
                {"ref": "http://example.com/", "target": {}},
                registry={"not-a-uri": {}},
            )
        )

    def test_non_empty_fragment_registry_key(self):
        _assert_invalid(
            _document(
                {"ref": "http://example.com/", "target": {}},
                registry={"http://example.com/#frag": {}},
            )
        )

    def test_relative_ref_without_base_uri_and_target(self):
        _assert_invalid(_document({"ref": "#foo", "target": {}}))

    def test_base_uri_in_then(self):
        _assert_invalid(
            _document(
                {
                    "ref": "http://example.com/",
                    "target": {},
                    "then": {
                        "base_uri": "http://example.com/",
                        "ref": "#",
                        "target": {},
                    },
                }
            )
        )

    def test_error_with_then(self):
        _assert_invalid(
            _document(
                {
                    "ref": "http://example.com/",
                    "error": True,
                    "then": {"ref": "#", "target": {}},
                }
            )
        )

    def test_target_and_error_with_then(self):
        _assert_invalid(
            _document(
                {
                    "ref": "http://example.com/",
                    "target": {},
                    "error": True,
                    "then": {"ref": "#", "target": {}},
                }
            )
        )

    def test_empty_why(self):
        _assert_invalid(
            _document({"ref": "http://example.com/", "target": {}, "why": {}})
        )

    def test_unknown_why_specification_key(self):
        _assert_invalid(
            _document(
                {
                    "ref": "http://example.com/",
                    "target": {},
                    "why": {
                        "specifications": [{"rfc": 3986, "typo": "nope"}],
                    },
                }
            )
        )

    def test_both_rfc_and_name_in_why_specification(self):
        _assert_invalid(
            _document(
                {
                    "ref": "http://example.com/",
                    "target": {},
                    "why": {
                        "specifications": [{"rfc": 3986, "name": "RFC 3986"}],
                    },
                }
            )
        )

    def test_non_integer_rfc_in_why_specification(self):
        _assert_invalid(
            _document(
                {
                    "ref": "http://example.com/",
                    "target": {},
                    "why": {"specifications": [{"rfc": 3986.5}]},
                }
            )
        )
