"""Public development fixture identities and issue-derived visible checks."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    repo: str
    instance: str
    base: str
    tree: str
    editable: str
    tests: str
    suite: str
    pythonpath: str
    visible_count: int
    protected_count: int
    reproducer: str
    error: str
    canary_sha256: str = ""

    @property
    def repro_path(self):
        return self.tests + "/test_koda_issue_reproduction.py"


MARSHMALLOW = Case(
    "marshmallow-code/marshmallow", "marshmallow-code__marshmallow-1359",
    "b40a0f4e33823e6d0f341f7e8684e359a99060d1", "56ab4168ce6d8c0cc990e6c2ae4f4c605ef2c6ef",
    "src", "tests", "tests", "/work/src", 911, 912,
    """from marshmallow import Schema, fields


def test_datetime_as_list_inner_field():
    class ExampleSchema(Schema):
        times = fields.List(fields.DateTime())

    ExampleSchema()
""", "AttributeError",
)

PVLIB = Case(
    "pvlib/pvlib-python", "pvlib__pvlib-python-1606",
    "c78b50f4337ecbe536a961336ca91a1176efc0e8", "09508d0d39c7b92e41a6d18565b9d33d5de41260",
    "pvlib", "pvlib/tests", "pvlib/tests/test_tools.py", "/work", 11, 11,
    """import numpy as np
from pvlib import tools


def test_one_observation_with_zero_width_search_interval():
    bounds = np.array([0.0])
    value, position = tools._golden_sect_DataFrame(
        {}, bounds, bounds, lambda params, key: 2.0 - params[key] ** 2
    )
    np.testing.assert_allclose(position, bounds)
    np.testing.assert_allclose(value, [2.0])
""", "Iterations exceeded maximum",
    "9d91a186e481bca1673abbb223d5b063b47ac98894a3eaf10fbe8eeab9cefcee",
)

SQLFLUFF = Case(
    "sqlfluff/sqlfluff", "sqlfluff__sqlfluff-1517",
    "304a197829f98e7425a46d872ada73176137e5ae", "c2e0eb73afd991831b334929fba5ae11261fc953",
    "src", "test", "test/dialects/ansi_test.py", "/work/src:/work", 53, 59,
    """from sqlfluff.core import Linter


def test_double_terminator_returns_a_parse_result():
    result = Linter().parse_string("select id from tbl;;")
    assert result is not None
""", "Dropped elements in sequence matching",
    "3886144b50234d5657ae9ceba248df14e9f23f292fee1fe953a9951069d0d160",
)

CASES = {"marshmallow-1359": MARSHMALLOW, "pvlib-1606": PVLIB, "sqlfluff-1517": SQLFLUFF}
