# JSON Referencing Test Suite

[![DOI](https://zenodo.org/badge/587468916.svg)](https://doi.org/10.5281/zenodo.14675569)

This repository contains a set of JSON objects that implementers of JSON referencing specifications can use to test their implementations.

It is meant to be language agnostic and should require only a JSON parser.
The conversion of the JSON objects into tests within a specific language and test framework of choice is left to be done by the implementer.

This suite is inspired by the [official JSON Schema Test Suite](https://github.com/json-schema-org/JSON-Schema-Test-Suite), where some of its tests originated.
Indeed JSON referencing is heavily influenced by JSON Schema, and it is only [recently](https://github.com/json-schema-org/referencing) that discussions have begun to formalize JSON referencing in a more cross-specification-amenable way.

## Structure of the Suite

The `tests` directory contains a set of folders corresponding to each specification which is tested by this suite.

Currently, this covers all modern JSON Schema specifications (notably, not yet OpenAPI specifications).
A `specifications.json` file is also included which maps each folder to a URL which identifies the specification (for JSON Schema these are known as "dialect ID"s).

Within each directory are tests corresponding to the particular specification.
Below is an example of such a test file, followed by a description of how to interpret the test.

```json
{
  "$schema": "../../test-schema.json",
  "registry": {
    "http://example.com/": {
      "definitions": {
        "foo": {
          "$id": "#foo",
          "foo": "bar"
        }
      }
    }
  },
  "tests": [
    {
      "base_uri": "http://example.com/",
      "ref": "#foo",
      "target": {
        "$id": "#foo",
        "foo": "bar"
      }
    }
  ]
}
```

Ignore the `$schema` property, it simply denotes that each test file satisfies a JSON Schema found at the given path.
The `registry` property is always present and contains a mapping between retrieval URIs and documents which are expected to be available for the duration of the tests.
The tests are found in the `tests` array, and each object within the array contains:

  * a `ref` key which is a reference to be resolved, along with an optional `base_uri` to use to resolve a relative reference against (may be omitted when `ref` is an absolute URI or when testing an expected failure without a base URI, and is forbidden inside `then`)

  * *either* a `target` key which is the expected JSON value resulting from resolving the reference (taking into account the registry, and which may be any JSON value such as an object, boolean, or JSON Pointer target), *or* an `error` key set to `true`, indicating that resolving the reference should produce some sort of error (because the reference is broken or somehow invalid)

  * an optional `then` key (only present alongside `target`), which itself is a further test (recursively), and which is meant to be resolved *statefully* given the result of parent tests

  * an optional `why` key containing a human-readable `summary` and/or `specifications` references explaining the expected behavior

### Optional Tests

Tests directly inside a specification directory cover required (`MUST`) behavior.
Where a specification defines non-mandatory behavior, tests are placed under an `optional` subdirectory split by requirement level:

  * `optional/should/` contains tests for behaviors the specification says implementations `SHOULD` support

  * `optional/may/` contains tests for behaviors the specification explicitly leaves optional (`MAY` support or not support)

These directories are only created for specifications that have tests at that level.
