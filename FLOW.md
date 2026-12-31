# SolveX flow

## Manual equation

1. The user types an equation in the Streamlit text box or CLI.
2. `parse_equation` applies the lowercase-letter whitelist, detects the single
   variable, and creates an exact `EquationState`.
3. `TutorAgent` checks that the equation is supported.
4. `solve` searches explicit rules with BFS, A*, or greedy search.
5. `verify_result` independently checks every transition and the final answer.
6. The app or CLI displays the detected variable, rule-template explanation,
   verified badge, and final answer.

## Picture equation

1. The user uploads a PNG, JPEG, or WebP image in the Streamlit Solve tab.
2. Local pix2tex recognizes formula text.
3. The recognized text is shown in an editable text box with a warning.
4. The user presses Use confirmed text, reviews the equation field, then presses Solve.
5. The equation enters the same `parse_equation` -> `TutorAgent` -> search -> verifier pipeline as manual input.

## Hint and check-my-work

- Hint requests use `hints.get_hint` on a verified optimal path.
- Check-my-work requests parse the original equation and each student line, then use `verifier.check_step` and MAL-RULE diagnosis.
- No language-model component participates in solving, hinting, checking, or explanation.

## Differentiate

1. The user types a derivative question or uploads a picture.
2. Whole-question pictures use local EasyOCR; formula pictures use local pix2tex.
3. The recognized text is shown for editing.
4. `calculus.parse_derivative_question` parses common d/dx, diff, derivative,
   and natural-language forms.
5. `calculus.differentiate` builds common derivative-rule steps.
6. `calculus.verify_derivative_step` independently checks each exact derivative
   target before the app or CLI displays it.
