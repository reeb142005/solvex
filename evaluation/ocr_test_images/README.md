# OCR evaluation image set

The evaluation requires ten genuine equation images collected by the SolveX
team: five printed and five handwritten. No image corpus or labels are included
in this repository. Do not generate substitute images and report them as
collected test data.

Place the images in this directory (subfolders are allowed) and create
`manifest.json` with exactly ten entries:

```json
{
  "images": [
    {
      "id": "printed-1",
      "category": "printed",
      "file": "printed/printed-1.png",
      "expected_text": "2x+3=11"
    }
  ]
}
```

Use unique nonempty IDs, `printed` or `handwritten` categories, paths relative
to this directory, and the exact equation text visible in each image. Include
five entries per category. Only contribute equation images that are safe to
share and contain no personal information.

Install the OCR extra with `python -m pip install -e ".[ocr]"`, then run
`python -m evaluation.ocr_eval`. Recognition is scored by exact text after
whitespace-only normalization; algebraic equivalence is not counted as a
transcription match. Missing images and recognition errors count as failures.
Without a manifest, the evaluator writes a `not_run` report and does not
calculate accuracy.
