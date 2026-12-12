# Speech interpretation

Three active blocks trigger onset with ten frames of lead-in. Finish after 600 ms of quiet. Reset over twelve seconds. Normalize Arabic variants before exact phrase matching. Add negative tests when expanding the vocabulary.

[intent_matcher.py](intent_matcher.py) [normalization.py](normalization.py) [segmentation.py](segmentation.py) [vocabulary.py](vocabulary.py)

Check from the project root with `.\.venv\Scripts\python.exe -m unittest -v`.

[Project guide](../../../README.md)
