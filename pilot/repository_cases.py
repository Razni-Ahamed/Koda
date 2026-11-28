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
    skipped: int = 0
    plugins: tuple = ()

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

# Development set expansion, 28 November 2026. Issue-only cases: no visible reproducer or wrong-repair canary.
# Each was checked in the grading sandbox: the visible module passes on the base, the protected module fails
# before the reference repair and passes after it. Package environments are listed in docs/repository-validation.md.
CASES.update({
    "pvlib-1072": Case("pvlib/pvlib-python", "pvlib__pvlib-python-1072", "04a523fafbd61bc2e49420963b84ed8e2bd1b3cf", "6b8d4796bac004656784ec57ec53b08a758a5e34",
        "pvlib", "pvlib/tests", "pvlib/tests/test_temperature.py", "/work", 17, 19, "", "", skipped=0, plugins=('pytest_mock',)),
    "pvlib-1154": Case("pvlib/pvlib-python", "pvlib__pvlib-python-1154", "0b8f24c265d76320067a5ee908a57d475cd1bb24", "60f01037deae184eba4f902ea5c9d704d88accd3",
        "pvlib", "pvlib/tests", "pvlib/tests/test_irradiance.py", "/work", 88, 88, "", "", skipped=10, plugins=('pytest_mock',)),
    "pvlib-1707": Case("pvlib/pvlib-python", "pvlib__pvlib-python-1707", "40e9e978c170bdde4eeee1547729417665dbc34c", "e6a4d8eef0a196421bafd5e04a64f157b6f25f91",
        "pvlib", "pvlib/tests", "pvlib/tests/test_iam.py", "/work", 30, 31, "", "", skipped=0, plugins=('pytest_mock',)),
    "pvlib-1854": Case("pvlib/pvlib-python", "pvlib__pvlib-python-1854", "27a3a07ebc84b11014d3753e4923902adf9a38c0", "93a7b10c247522d4224a01bae426f72a31d960be",
        "pvlib", "pvlib/tests", "pvlib/tests/test_pvsystem.py", "/work", 281, 282, "", "", skipped=0, plugins=('pytest_mock',)),
    "pydicom-1139": Case("pydicom/pydicom", "pydicom__pydicom-1139", "b9fb05c177b685bf683f7f57b2d57374eb7d882d", "5569920b83c3ccee6695850e6e8202cddac1171d",
        "pydicom", "pydicom/tests", "pydicom/tests/test_valuerep.py", "/work", 38, 41, "", "", skipped=0, plugins=()),
    "pydicom-1256": Case("pydicom/pydicom", "pydicom__pydicom-1256", "49a3da4a3d9c24d7e8427a25048a1c7d5c4f7724", "cf3db18aad86130fd3a87b22af2ac3d8a82f6350",
        "pydicom", "pydicom/tests", "pydicom/tests/test_json.py", "/work", 22, 23, "", "", skipped=0, plugins=()),
    "pydicom-1413": Case("pydicom/pydicom", "pydicom__pydicom-1413", "f909c76e31f759246cec3708dadd173c5d6e84b1", "7afea20cd1f01a832867343c4051aff61dac70d7",
        "pydicom", "pydicom/tests", "pydicom/tests/test_valuerep.py", "/work", 266, 304, "", "", skipped=0, plugins=()),
    "pydicom-1694": Case("pydicom/pydicom", "pydicom__pydicom-1694", "f8cf45b6c121e5a4bf4a43f71aba3bc64af3db9c", "fe3510c6c03b685952201d1619e6aee7a4a38ea1",
        "pydicom", "pydicom/tests", "pydicom/tests/test_json.py", "/work", 26, 27, "", "", skipped=0, plugins=()),
    "astroid-1196": Case("pylint-dev/astroid", "pylint-dev__astroid-1196", "39c2a9805970ca57093d32bbaf0e6a63e05041d8", "fca85d4923264661de8aca23f4387100d9f7be26",
        "astroid", "tests", "tests/unittest_python3.py", "/work", 24, 26, "", "", skipped=0, plugins=()),
    "astroid-1866": Case("pylint-dev/astroid", "pylint-dev__astroid-1866", "6cf238d089cf4b6753c94cfc089b4a47487711e5", "3c528087107bd5fedaf2db070c2aa82f6f5fadb0",
        "astroid", "tests", "tests/unittest_brain_builtin.py", "/work", 14, 16, "", "", skipped=0, plugins=()),
})
