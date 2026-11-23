EfficientNet-B0 Specialists with Test-Time Augmentation and Grad-CAM for
Interpretable Parkinson's Disease Screening from Spiral and Wave Drawings

LaTeX source of the manuscript submitted to Neural Computing and Applications
(Springer Nature).

FILES
  manuscript.tex   Main manuscript (IEEEtran, conference option). Anonymised:
                   no author names, as required for review.
  title_page.tex   Separate title page: authors, affiliations, e-mail addresses,
                   author contributions and acknowledgements.
  figures/         fig1.jpg .. fig7.png, referenced by manuscript.tex.

COMPILING
  Overleaf:  New Project -> Upload Project -> this zip -> Recompile.
             Set the main document to manuscript.tex (Menu -> Main document).
             Compile title_page.tex separately when you need that PDF.
  Locally:   pdflatex manuscript.tex   (run twice; no BibTeX needed - the
             references are a thebibliography list inside the .tex)

BEFORE SUBMITTING
  In the Data Availability Statement (Section "Statement and Declarations" of
  manuscript.tex), replace YOUR-KAGGLE-USERNAME with your Kaggle account name
  after uploading dataset_release/augmented_hw_dataset.zip to Kaggle.
