"""Streamlit user interface for the SolveX algebra tutor."""

import streamlit as st

from solvex.agent import Request, TutorAgent
from solvex.ocr import (
    OCRInputError,
    OCRRecognitionError,
    OCRUnavailable,
    recognize_equation_image,
    recognize_question_image,
)
from solvex.state import Status
from solvex.student_model import (
    SKILLS,
    StudentModel,
    choose_next_difficulty,
)

st.set_page_config(page_title="SolveX - Every step, verified")
st.title("SolveX - Every step, verified")

if "student_model" not in st.session_state:
    st.session_state.student_model = StudentModel()
student_model = st.session_state.student_model

agent = TutorAgent()

solve_tab, differentiate_tab, hint_tab, check_tab = st.tabs(
    ["Solve", "Differentiate", "Hint", "Check my work"]
)

with solve_tab:
    uploaded_image = st.file_uploader(
        "Optional equation image",
        type=["png", "jpg", "jpeg"],
        key="equation_image",
    )
    if st.button("Recognize equation text", key="recognize_image_button"):
        if uploaded_image is None:
            st.error("Upload an image before requesting recognition.")
        else:
            try:
                with st.spinner("Recognizing formula text locally..."):
                    recognized_text = recognize_equation_image(
                        uploaded_image.getvalue()
                    )
            except (OCRInputError, OCRRecognitionError, OCRUnavailable) as error:
                st.error(str(error))
            else:
                st.session_state["ocr_recognized_text"] = recognized_text
                st.info(
                    "Review or edit the recognized text below; it will not be "
                    "parsed until you submit it to SolveX."
                )

    if "ocr_recognized_text" in st.session_state:
        st.text_area(
            "Recognized text — confirm or edit before solving",
            key="ocr_recognized_text",
        )
        if st.button("Use confirmed text", key="confirm_ocr_text_button"):
            st.session_state["solve_equation"] = st.session_state[
                "ocr_recognized_text"
            ]
            st.info(
                "Text copied to the equation field. Review it there, then press "
                "Solve to parse and verify it."
            )

    equation = st.text_input("Equation", key="solve_equation")
    strategy = st.selectbox(
        "Search strategy", ("astar", "bfs", "greedy"), key="solve_strategy"
    )
    if st.button("Solve", key="solve_button"):
        response = agent.handle(
            Request(
                kind="solve",
                equation=equation,
                strategy=strategy,
            )
        )
        if not response.ok or not response.verified:
            st.error(response.message)
        else:
            if response.variable is not None:
                st.caption(f"Solving for: {response.variable}")
            for index, step in enumerate(response.steps, start=1):
                st.success(
                    f"{index}. {step.before.pretty()} -> {step.after.pretty()} "
                    "[verified]"
                )
                st.write(step.explanation)
                st.caption(f"Why: {step.justification}")

            if response.status is Status.SOLVED:
                st.success(response.message)
            elif response.status in (Status.NO_SOLUTION, Status.INFINITE):
                st.info(response.message)
            else:
                st.error(response.message)

            with st.expander("How SolveX searched"):
                if response.search_stats is None:
                    st.write("No search was needed.")
                else:
                    st.write(
                        f"Nodes expanded: {response.search_stats['nodes_expanded']}"
                    )
                    st.write(
                        f"Nodes generated: {response.search_stats['nodes_generated']}"
                    )
                    st.write(f"Strategy used: {response.search_stats['strategy']}")

with hint_tab:
    hint_equation = st.text_input("Equation", key="hint_equation")
    hint_level = st.slider(
        "Hint level", min_value=1, max_value=4, value=1, key="hint_level"
    )
    if st.button("Next hint", key="hint_button"):
        response = agent.handle(
            Request(
                kind="hint",
                equation=hint_equation,
                hint_level=hint_level,
            )
        )
        if not response.ok or not response.verified:
            st.error(response.message)
        else:
            if response.variable is not None:
                st.caption(f"Solving for: {response.variable}")
            st.info(response.message)

with differentiate_tab:
    st.subheader("Differentiate")
    def confirm_derivative_ocr() -> None:
        """Copy OCR text into the text input before it is instantiated."""
        st.session_state["derivative_question_input"] = st.session_state[
            "derivative_ocr_text"
        ]

    derivative_question = st.text_input(
        "Derivative question",
        key="derivative_question_input",
        help="Try d/dx(x^2), diff(x^2,x), or differentiate x^2 with respect to x.",
    )
    uploaded_derivative_image = st.file_uploader(
        "Optional derivative picture",
        type=["png", "jpg", "jpeg", "webp"],
        key="derivative_image",
    )
    if uploaded_derivative_image is not None:
        ocr_mode = st.radio(
            "Picture content",
            ("Whole question", "Formula only"),
            key="derivative_ocr_mode",
        )
        if st.button("Recognize picture", key="recognize_derivative_image"):
            try:
                with st.spinner("Recognizing the picture locally..."):
                    if ocr_mode == "Whole question":
                        recognized = recognize_question_image(
                            uploaded_derivative_image.getvalue()
                        )
                    else:
                        recognized = recognize_equation_image(
                            uploaded_derivative_image.getvalue()
                        )
            except (OCRInputError, OCRRecognitionError, OCRUnavailable) as error:
                st.error(str(error))
            else:
                st.session_state["derivative_ocr_text"] = recognized
                st.info("Review or edit the recognized text before differentiating.")

    if "derivative_ocr_text" in st.session_state:
        st.text_area(
            "Recognized derivative text",
            key="derivative_ocr_text",
        )
        if st.button(
            "Use confirmed picture text",
            key="confirm_derivative_ocr",
            on_click=confirm_derivative_ocr,
        ):
            pass

    if st.button("Differentiate", key="differentiate_button"):
        response = agent.handle(
            Request(
                kind="differentiate",
                equation=st.session_state.get("derivative_question_input", ""),
            )
        )
        if not response.ok or not response.verified:
            st.error(response.message)
        else:
            st.caption(f"Differentiating with respect to: {response.variable}")
            for index, step in enumerate(response.calculus_steps, start=1):
                st.success(
                    f"{index}. {step.before} -> {step.after} [verified]"
                )
                st.write(step.explanation)
                st.caption(f"Why: {step.justification}")
            st.success(response.message)

with check_tab:
    check_equation = st.text_input("Equation", key="check_equation")
    student_work = st.text_area(
        "Your work (one equation per line)", key="student_work"
    )
    suggested_skill = choose_next_difficulty(student_model)
    practiced_skill = st.selectbox(
        "Skill practiced",
        SKILLS,
        index=SKILLS.index(suggested_skill),
        key="check_skill",
    )
    if st.button("Check my work", key="check_button"):
        lines = student_work.splitlines()
        response = agent.handle(
            Request(
                kind="check",
                equation=check_equation,
                student_lines=lines,
            )
        )
        if not response.ok or not response.verified:
            st.error(response.message)
        elif response.check_report is None:
            st.error(response.message)
        else:
            for line in response.check_report.per_line:
                student_model.observe(practiced_skill, correct=line.valid)
                display = f"{line.index + 1}. {line.text}"
                if line.valid:
                    st.success(display)
                else:
                    st.error(display)
            if response.check_report.first_error_index is not None:
                st.error(response.check_report.message)
            else:
                st.success(response.check_report.message)

with st.sidebar:
    st.subheader("Skill mastery")
    for skill in SKILLS:
        probability = student_model.mastery[skill]
        st.progress(
            probability,
            text=f"{skill.title()} — {probability:.0%}",
        )
    st.caption(
        f"Suggested next skill: {choose_next_difficulty(student_model)}"
    )
