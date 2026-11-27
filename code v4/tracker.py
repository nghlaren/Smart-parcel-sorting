# tracker.py
from collections import OrderedDict, deque
import numpy as np


class CentroidTracker:
    """
    Centroid tracker với class voting.
    Chỉ xác nhận quyết định sau khi VOTE_CONFIRM frame liên tiếp cùng class.
    """

    def __init__(self, max_disappeared=15, vote_window=6, vote_confirm=4):
        self.next_id         = 0
        self.objects         = OrderedDict()  # id → centroid
        self.info            = OrderedDict()  # id → info đã confirmed
        self.vote_buf        = OrderedDict()  # id → deque of class names
        self.confirmed       = OrderedDict()  # id → bool
        self.disappeared     = OrderedDict()  # id → int

        self.max_disappeared = max_disappeared
        self.vote_window     = vote_window
        self.vote_confirm    = vote_confirm

    def _centroid(self, bbox):
        x1, y1, x2, y2 = bbox
        return ((x1 + x2) // 2, (y1 + y2) // 2)

    def _dominant(self, buf):
        """Class chiếm đa số trong buf, None nếu chưa đủ vote_confirm."""
        if len(buf) < self.vote_confirm:
            return None
        counts = {}
        for c in buf:
            counts[c] = counts.get(c, 0) + 1
        best = max(counts, key=counts.get)
        return best if counts[best] >= self.vote_confirm else None

    def register(self, centroid, info):
        oid = self.next_id
        self.objects[oid]     = centroid
        self.info[oid]        = info
        self.vote_buf[oid]    = deque(maxlen=self.vote_window)
        self.vote_buf[oid].append(info["class"])
        self.confirmed[oid]   = False
        self.disappeared[oid] = 0
        self.next_id += 1

    def deregister(self, oid):
        for d in (self.objects, self.info, self.vote_buf,
                  self.confirmed, self.disappeared):
            del d[oid]

    def update(self, detections):
        """
        detections: list of {"bbox": [...], "info": {"class": ..., "decision": ...}}
        Trả về OrderedDict: id → {"centroid", "info", "stable"}
        """
        if not detections:
            for oid in list(self.disappeared):
                self.disappeared[oid] += 1
                if self.disappeared[oid] > self.max_disappeared:
                    self.deregister(oid)
            return self._result()

        input_centroids = [self._centroid(d["bbox"]) for d in detections]
        input_infos     = [d["info"] for d in detections]

        if not self.objects:
            for c, i in zip(input_centroids, input_infos):
                self.register(c, i)
            return self._result()

        obj_ids   = list(self.objects.keys())
        obj_cents = list(self.objects.values())

        D = np.linalg.norm(
            np.array(obj_cents)[:, None] - np.array(input_centroids)[None, :],
            axis=2
        )
        rows = D.min(axis=1).argsort()
        cols = D.argmin(axis=1)[rows]

        used_rows, used_cols = set(), set()
        for row, col in zip(rows, cols):
            if row in used_rows or col in used_cols:
                continue
            oid      = obj_ids[row]
            new_info = input_infos[col]

            self.objects[oid]     = input_centroids[col]
            self.disappeared[oid] = 0

            # Voting — chỉ update nếu chưa confirmed
            if not self.confirmed[oid]:
                self.vote_buf[oid].append(new_info["class"])
                dominant = self._dominant(self.vote_buf[oid])
                if dominant is not None:
                    stable_info          = dict(new_info)
                    stable_info["class"] = dominant
                    self.info[oid]       = stable_info
                    self.confirmed[oid]  = True
                else:
                    self.info[oid] = new_info  # hiển thị tạm
            # Đã confirmed → giữ nguyên, không thay đổi

            used_rows.add(row)
            used_cols.add(col)

        for row in range(len(obj_cents)):
            if row not in used_rows:
                oid = obj_ids[row]
                self.disappeared[oid] += 1
                if self.disappeared[oid] > self.max_disappeared:
                    self.deregister(oid)

        for col in range(len(input_centroids)):
            if col not in used_cols:
                self.register(input_centroids[col], input_infos[col])

        return self._result()

    def _result(self):
        return OrderedDict(
            (oid, {
                "centroid": self.objects[oid],
                "info":     self.info[oid],
                "stable":   self.confirmed[oid],
            })
            for oid in self.objects
        )
