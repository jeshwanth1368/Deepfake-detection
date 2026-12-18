# Veriscope 2 evaluation

The following are exploratory measurements of separate checks. None establishes an accuracy figure for a complete post. The interface exposes individual scores so that disagreements remain visible.

| Check and threshold | Correct | Accuracy | Fake flagged | Fake missed | Real cleared | Real flagged |
|---|---:|---:|---:|---:|---:|---:|
| Full-frame ViT, 50% | 25 / 40 | 62.5% | 11 | 9 | 14 | 6 |
| Secondary StyleGAN portrait check, 50% | 889 / 1,168 | 76.1% | 451 | 134 | 438 | 145 |
| Voice review, 20% mean | 31 / 50 | 62.0% | 13 | 12 | 18 | 7 |

These samples differ in size and content. Do not use the rows as a head-to-head comparison. A model score is not a calibrated probability. A cutoff is a review rule, not proof. Treat results close to either side of a cutoff with particular caution.

## Images

Source [TheKernel01/140k-Real-and-Fake-Faces](https://huggingface.co/datasets/TheKernel01/140k-Real-and-Fake-Faces). The test files contain centered FFHQ photographs and StyleGAN portraits. No face images from this dataset are bundled. The off-the-shelf ViT saw 10 examples per label per test shard, drawn with seed 42. Its pretraining overlap with this corpus is unknown.

The optional portrait classifier is an original logistic regression model using grayscale residual statistics and periodic texture patterns. It used 3,000 images per class from training shard 0. An earlier frequency baseline was tried on 500 test images. Its results informed the feature redesign. The final sample uses different rows, excluding both that exploratory subset and the 40 ViT rows, and excludes exact training byte matches. Scores can reflect compression or the image collection process. This check is only intended for single tightly cropped portraits. It has not been validated on modern diffusion models, expression swaps, mixed scenes or video.

## Audio

Source [Hemg/Deepfake-Audio-Dataset](https://huggingface.co/datasets/Hemg/Deepfake-Audio-Dataset). This small dataset has a single train split. The application did not fit audio weights on it. We used 10 clips for initial model exploration and 20 further clips for threshold development. The first Spectra model missed all five synthetic examples in the initial ten. With the replacement model, a 50% cutoff on the next 20 clips missed 9 of 10 synthetic examples. We lowered the review threshold to 20% to catch more suspected clips. The final reported set uses 50 other rows sampled evenly by label, excluding all 30 previously reviewed rows.

These clips may share speakers and synthesis methods with the development examples. There is no guarantee of independence from upstream pretraining. Four-second windows from the first minute are checked for speech. The score is the mean of up to four eligible window scores. No eligible window means no assessment. All 50 evaluation clips had a score. Voice detection is experimental. It should never be used for identity checks.

## Reproduction

The eval directory includes per-example CSVs with the source shard, row, ground-truth label (1 means fake), score and threshold decision. Initial and development files document discarded trials. Keep them for the exclusion lists.

Use a separate Python 3.12 virtual environment with requirements.txt plus pyarrow 26.0.1 and scikit-learn 1.8.0. Obtain the source datasets from their publishers under the applicable terms. Name the first training shard training.parquet and the test shards face0.parquet and face1.parquet. Name the Hemg parquet audio.parquet. Put them in one directory. From a copy of the project root run the following, replacing DATA_DIRECTORY with that path. These commands overwrite evaluation files and retrain the portrait weights.

    python eval/check.py image DATA_DIRECTORY
    python eval/train_portrait.py DATA_DIRECTORY
    python eval/check.py audio DATA_DIRECTORY
    python eval/metrics.py

Use the supplied labels for reproducibility. Numerical rounding, runtime versions and changes to remote datasets may change results.

## What was verified

Automated integration tests cover bad inputs, privacy controls, mocked search success and failure, text comparison, Hindi and Telugu negation examples, visual comparison, the blur map, portrait scoring, silence and MP4 sampling. Separate checks used the live publisher endpoints, a ten-second video with speech, and a browser including JSON and PDF downloads, history, deletion and mobile layout. Tests were run in a Linux workspace. The Windows libraries were downloaded and extracted. A native Windows launch remains unverified.

No measured accuracy is claimed for general news, video deepfakes, local edit boundaries, Hindi, Telugu or the combined workflow. Before real deployment, use independent speaker-, generator-, event- and device-disjoint evaluation sets.
