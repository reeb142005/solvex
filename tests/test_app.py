"""Smoke tests for the Streamlit interface."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import solvex.ocr
from solvex.agent import Request, Response, TutorAgent

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def test_solve_tab_shows_verified_steps_and_final_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = AppTest.from_file(str(APP_PATH)).run()

    app.text_input(key="solve_equation").set_value("2x+3=11")
    app.button(key="solve_button").click().run()

    assert not app.exception
    assert app.title[0].value == "SolveX - Every step, verified"
    assert any("[verified]" in element.value for element in app.success)
    assert any("Solution: x = 4" in element.value for element in app.success)


@pytest.mark.parametrize(
    ("equation", "answer"),
    [("2y+3=11", "Solution: y = 4"), ("3(t-2)=t+4", "Solution: t = 5")],
)
def test_solve_tab_accepts_y_and_t(
    equation: str, answer: str
) -> None:
    app = AppTest.from_file(str(APP_PATH)).run()
    app.text_input(key="solve_equation").set_value(equation)
    app.button(key="solve_button").click().run()

    assert not app.exception
    assert any(answer in element.value for element in app.success)
    assert any(
        f"Solving for: {equation[1] if equation.startswith('2') else 't'}"
        in element.value
        for element in app.caption
    )


def test_differentiate_tab_shows_verified_derivative_steps() -> None:
    app = AppTest.from_file(str(APP_PATH)).run()
    app.text_input(key="derivative_question_input").set_value("d/dx(x^2)")
    app.button(key="differentiate_button").click().run()

    assert not app.exception
    assert any("[verified]" in element.value for element in app.success)
    assert any("Derivative: x = 2*x" in element.value for element in app.success)


def test_derivative_ocr_confirmation_updates_text_input(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        solvex.ocr,
        "recognize_question_image",
        lambda _image_bytes: "Differentiate x^2 with respect to x",
    )
    app = AppTest.from_file(str(APP_PATH)).run()

    app.file_uploader[1].upload("question.png", b"test image", "image/png").run()
    app.button(key="recognize_derivative_image").click().run()
    assert app.text_area(key="derivative_ocr_text").value == (
        "Differentiate x^2 with respect to x"
    )

    app.button(key="confirm_derivative_ocr").click().run()

    assert not app.exception
    assert app.text_input(key="derivative_question_input").value == (
        "Differentiate x^2 with respect to x"
    )


def test_check_tab_shows_a_wrong_line_and_agent_diagnosis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = AppTest.from_file(str(APP_PATH)).run()

    app.text_input(key="check_equation").set_value("x+3=7")
    app.text_area(key="student_work").set_value("x=7+3")
    app.button(key="check_button").click().run()

    assert not app.exception
    assert any("x=7+3" in element.value for element in app.error)
    assert any("without changing its sign" in element.value for element in app.error)
    assert app.session_state["student_model"].mastery["distribute"] == pytest.approx(
        0.14576271186440679
    )


def test_check_observation_updates_mastery_and_sidebar_bars(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = AppTest.from_file(str(APP_PATH)).run()

    model = app.session_state["student_model"]
    app.text_input(key="check_equation").set_value("2x+3=11")
    app.text_area(key="student_work").set_value("2x=8")
    app.selectbox(key="check_skill").set_value("distribute")
    app.button(key="check_button").click().run()

    assert not app.exception
    assert model.mastery["distribute"] == pytest.approx(0.6926829268292683)
    assert len(app.sidebar.progress) == 5


def test_ocr_text_requires_confirmation_then_a_separate_solve(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        solvex.ocr,
        "recognize_equation_image",
        lambda _image_bytes: "2x=8",
    )
    handled_requests: list[Request] = []
    original_handle = TutorAgent.handle

    def track_handle(self: TutorAgent, request: Request) -> Response:
        handled_requests.append(request)
        return original_handle(self, request)

    monkeypatch.setattr(TutorAgent, "handle", track_handle)
    app = AppTest.from_file(str(APP_PATH)).run()

    app.file_uploader[0].upload("equation.png", b"test image", "image/png").run()
    app.button(key="recognize_image_button").click().run()

    assert not app.exception
    assert app.text_area(key="ocr_recognized_text").value == "2x=8"
    assert handled_requests == []

    app.button(key="confirm_ocr_text_button").click().run()

    assert app.text_input(key="solve_equation").value == "2x=8"
    assert handled_requests == []

    app.button(key="solve_button").click().run()

    assert not app.exception
    assert len(handled_requests) == 1
    assert handled_requests[0].equation == "2x=8"
