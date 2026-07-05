"""YoloPerceptor: the real-time workhorse (ultralytics YOLO11 + ByteTrack).

`ultralytics` is an optional extra (it pulls torch). We import it lazily so the
base install and the test suite stay light; enabling YOLO without it installed
raises a clear hint.
"""

from __future__ import annotations

from dronemind.config import YoloConfig
from dronemind.perception.base import Perceptor
from dronemind.types import BBox, Detection, Frame, Perception


class YoloPerceptor(Perceptor):
    name = "yolo"

    def __init__(self, cfg: YoloConfig) -> None:
        try:
            from ultralytics import YOLO
        except ImportError as e:  # pragma: no cover - env-dependent
            raise ImportError(
                "YoloPerceptor needs the 'yolo' extra: `uv sync --extra yolo`"
            ) from e

        self._cfg = cfg
        self._model = YOLO(cfg.model)
        self._names: dict[int, str] = self._model.names
        # Resolve requested class labels -> ids once, for filtering.
        self._keep_ids: set[int] | None = None
        if cfg.classes:
            wanted = {c.lower() for c in cfg.classes}
            self._keep_ids = {i for i, n in self._names.items() if n.lower() in wanted}

    def perceive(self, frame: Frame) -> Perception:
        # track() keeps ByteTrack ids stable across frames; predict() would not.
        if self._cfg.track:
            results = self._model.track(
                frame.image, conf=self._cfg.conf, persist=True, verbose=False
            )
        else:
            results = self._model.predict(
                frame.image, conf=self._cfg.conf, verbose=False
            )

        detections = self._to_detections(results[0]) if results else []
        return Perception(
            frame_index=frame.index,
            timestamp=frame.timestamp,
            source=self.name,
            detections=detections,
        )

    def _to_detections(self, result) -> list[Detection]:
        boxes = getattr(result, "boxes", None)
        if boxes is None or boxes.xyxy is None:
            return []

        xyxy = boxes.xyxy.cpu().numpy()
        confs = boxes.conf.cpu().numpy()
        class_ids = boxes.cls.cpu().numpy().astype(int)
        track_ids = (
            boxes.id.cpu().numpy().astype(int) if boxes.id is not None else None
        )

        out: list[Detection] = []
        for i, (x1, y1, x2, y2) in enumerate(xyxy):
            cid = int(class_ids[i])
            if self._keep_ids is not None and cid not in self._keep_ids:
                continue
            out.append(
                Detection(
                    label=self._names.get(cid, str(cid)),
                    confidence=float(confs[i]),
                    bbox=BBox(float(x1), float(y1), float(x2), float(y2)),
                    class_id=cid,
                    track_id=int(track_ids[i]) if track_ids is not None else None,
                )
            )
        return out
