"""Exercise the PPT checker without touching the submitted deck."""
from io import BytesIO
from zipfile import ZipFile

import pytest

from scripts.check_deliverables import check_chart


@pytest.mark.parametrize("labels,values,error", [
    (["A", "B"], [0.2, 0.4], None),
    (["B", "A"], [0.2, 0.4], "labels"),
    (["A", "B"], [0.4, 0.2], "p10"),
    (["A", "B"], [0.2], "p10"),
])
def test_chart_matches_each_model_to_its_score(labels, values, error):
    def points(items):
        return "".join(f'<c:pt idx="{i}"><c:v>{x}</c:v></c:pt>' for i, x in enumerate(items))

    xml = f"""<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart">
        <c:ser>
            <c:cat><c:strLit>{points(labels)}</c:strLit></c:cat>
            <c:val><c:numLit>{points(values)}</c:numLit></c:val>
        </c:ser>
    </c:chartSpace>"""
    rows = [{"p10": 0.2}, {"p10": 0.4}]
    with ZipFile(BytesIO(), "w") as deck:
        deck.writestr("ppt/charts/chart1.xml", xml)
        if error is None:
            check_chart(deck, 1, rows, ["p10"], ["A", "B"])
        else:
            with pytest.raises(ValueError, match=error):
                check_chart(deck, 1, rows, ["p10"], ["A", "B"])
