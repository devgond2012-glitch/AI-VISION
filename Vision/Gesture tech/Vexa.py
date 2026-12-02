"""
Vexa.py  —  Vexa 3D Gesture Viewer  (single-file, MediaPipe 0.10+ compatible)
=================================================================================
Run:   python Vexa.py

On first run the hand-tracking model (~8 MB) is downloaded automatically to the
same folder as this script and cached for every subsequent launch.

Controls
--------
  L        Load model (.obj / .stl)
  R        Reset view
  W        Toggle webcam / gesture control
  F        Toggle fullscreen
  Q / Esc  Quit
  Mouse drag (3D area)   Rotate model
  Mouse wheel            Zoom
"""

# ── stdlib ────────────────────────────────────────────────────────────────────
import os, sys, struct, time, threading, urllib.request, queue
from typing import Any, Optional, Callable, Protocol

# ── third-party ───────────────────────────────────────────────────────────────
import cv2
import numpy as np
from mediapipe import Image as MpImage, ImageFormat
from mediapipe.tasks.python.core.base_options import BaseOptions
from mediapipe.tasks.python.vision import (
    HandLandmarker, HandLandmarkerOptions, RunningMode
)

# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 1 — MODEL FILE  (auto-download on first run)
# ══════════════════════════════════════════════════════════════════════════════

MODEL_URL  = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
MODEL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hand_landmarker.task")

def ensure_model() -> str:
    """Download hand_landmarker.task if not already present. Returns local path."""
    if os.path.isfile(MODEL_FILE) and os.path.getsize(MODEL_FILE) > 0:
        return MODEL_FILE
    print(f"[Model] Downloading hand landmarker model (~8 MB) …")
    print(f"[Model] Saving to: {MODEL_FILE}")
    temp_file = MODEL_FILE + ".download"
    try:
        urllib.request.urlretrieve(MODEL_URL, temp_file,
            reporthook=lambda b, bs, total:
                print(f"\r[Model] {min(b*bs,total)//1024} / {total//1024} KB", end="", flush=True)
        )
        if os.path.getsize(temp_file) == 0:
            raise ValueError("Downloaded hand landmarker model is empty")
        os.replace(temp_file, MODEL_FILE)
        print(f"\n[Model] Download complete.")
        return MODEL_FILE
    except Exception as e:
        try:
            os.remove(temp_file)
        except FileNotFoundError:
            pass
        print(f"\n[Model] ERROR: {e}")
        print("[Model] Please download manually from:")
        print(f"        {MODEL_URL}")
        print(f"        Save as: {MODEL_FILE}")
        sys.exit(1)


# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 2 — 3-D MATH  (pure NumPy, no OpenGL)
# ══════════════════════════════════════════════════════════════════════════════

def _perspective(fov_deg, aspect, near, far):
    f = 1.0 / np.tan(np.radians(fov_deg) / 2.0)
    return np.array([
        [f/aspect, 0,  0,                            0],
        [0,        f,  0,                            0],
        [0,        0,  (far+near)/(near-far), (2*far*near)/(near-far)],
        [0,        0, -1,                            0],
    ], dtype=np.float64)

def _look_at(eye, center, up):
    f = center-eye;  f /= np.linalg.norm(f)
    s = np.cross(f, up); s /= np.linalg.norm(s)
    u = np.cross(s, f)
    return np.array([
        [ s[0],  s[1],  s[2], -np.dot(s,eye)],
        [ u[0],  u[1],  u[2], -np.dot(u,eye)],
        [-f[0], -f[1], -f[2],  np.dot(f,eye)],
        [ 0,     0,     0,     1            ],
    ], dtype=np.float64)

def _rx(d):
    r=np.radians(d); c,s=np.cos(r),np.sin(r)
    return np.array([[1,0,0,0],[0,c,-s,0],[0,s,c,0],[0,0,0,1]],dtype=np.float64)
def _ry(d):
    r=np.radians(d); c,s=np.cos(r),np.sin(r)
    return np.array([[c,0,s,0],[0,1,0,0],[-s,0,c,0],[0,0,0,1]],dtype=np.float64)
def _rz(d):
    r=np.radians(d); c,s=np.cos(r),np.sin(r)
    return np.array([[c,-s,0,0],[s,c,0,0],[0,0,1,0],[0,0,0,1]],dtype=np.float64)
def _scale(s):
    return np.diag([s,s,s,1.0]).astype(np.float64)

def _project(pts3d, mvp, W, H):
    h    = np.hstack([pts3d, np.ones((len(pts3d),1))])
    clip = (mvp @ h.T).T
    w    = clip[:,3:4]
    ndc  = clip[:,:3] / np.where(np.abs(w)<1e-9, 1e-9, w)
    px   = ((ndc[:,0]+1)*0.5*W).astype(int)
    py   = ((1-(ndc[:,1]+1)*0.5)*H).astype(int)
    return np.stack([px,py],axis=1), clip[:,2]


# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 3 — MODEL LOADER  (.obj + .stl)
# ══════════════════════════════════════════════════════════════════════════════

class ModelLoader:
    TARGET = 2.5

    def load(self, path: str) -> Optional[dict]:
        ext = os.path.splitext(path)[1].lower()
        try:
            if ext == ".obj":
                data = self._obj(path)
            elif ext == ".stl":
                data = self._stl(path)
            else:
                raise ValueError(f"Unsupported model format: {ext or '(no extension)'}")
            if data is None: return None
            return self._norm(data)
        except Exception as e:
            print(f"[Loader] {e}"); import traceback; traceback.print_exc(); return None

    def _obj(self, path):
        verts, faces = [], []
        with open(path,"r",errors="ignore") as f:
            for line in f:
                line = line.strip()
                if line.startswith("v "):
                    p = line.split()
                    verts.append([float(p[1]),float(p[2]),float(p[3])])
                elif line.startswith("f "):
                    idx = []
                    for item in line.split()[1:]:
                        raw_idx = int(item.split("/")[0])
                        if raw_idx == 0:
                            raise ValueError("OBJ: vertex indices are 1-based")
                        idx.append(raw_idx - 1 if raw_idx > 0 else len(verts) + raw_idx)
                    for i in range(1,len(idx)-1):
                        faces.append([idx[0],idx[i],idx[i+1]])
        if not verts: raise ValueError("OBJ: no vertices")
        return {"v": np.array(verts,dtype=np.float64),
                "f": np.array(faces, dtype=np.int32)}

    def _stl(self, path):
        with open(path,"rb") as f: hdr=f.read(80)
        if b"solid" in hdr[:5] and not self._bin_stl(path):
            return self._ascii_stl(path)
        return self._binary_stl(path)

    def _bin_stl(self, path):
        with open(path,"rb") as f:
            f.read(80)
            try:
                n=struct.unpack("<I",f.read(4))[0]
                return abs(os.path.getsize(path)-(80+4+n*50))<10
            except (OSError, struct.error): return False

    def _binary_stl(self, path):
        verts,faces=[],[]
        with open(path,"rb") as f:
            f.read(80); n=struct.unpack("<I",f.read(4))[0]
            for _ in range(n):
                f.read(12)
                v0=struct.unpack("<fff",f.read(12))
                v1=struct.unpack("<fff",f.read(12))
                v2=struct.unpack("<fff",f.read(12))
                f.read(2)
                b=len(verts); verts.extend([v0,v1,v2]); faces.append([b,b+1,b+2])
        return {"v":np.array(verts,dtype=np.float64),"f":np.array(faces,dtype=np.int32)}

    def _ascii_stl(self, path):
        verts,faces,buf=[],[],[]
        with open(path,"r",errors="ignore") as f:
            for line in f:
                if line.strip().startswith("vertex"):
                    p=line.split(); buf.append([float(p[1]),float(p[2]),float(p[3])])
                    if len(buf)==3:
                        b=len(verts); verts.extend(buf); faces.append([b,b+1,b+2]); buf=[]
        return {"v":np.array(verts,dtype=np.float64),"f":np.array(faces,dtype=np.int32)}

    def _norm(self, data):
        v=np.asarray(data["v"], dtype=np.float64)
        f=np.asarray(data["f"], dtype=np.int32)
        if v.ndim != 2 or v.shape[1] != 3 or len(v) == 0:
            raise ValueError("Model must contain 3D vertices")
        if f.ndim != 2 or f.shape[1] != 3 or len(f) == 0:
            raise ValueError("Model must contain triangular faces")
        if not np.isfinite(v).all():
            raise ValueError("Model vertices must be finite")
        if np.any(f < 0) or np.any(f >= len(v)):
            raise ValueError("Model face references an invalid vertex")
        v=v.copy()
        mn,mx=v.min(0),v.max(0); v-=(mn+mx)/2
        sp=(mx-mn).max()
        if sp>1e-9: v*=self.TARGET/sp
        v0,v1,v2=v[f[:,0]],v[f[:,1]],v[f[:,2]]
        n=np.cross(v1-v0,v2-v0)
        ln=np.linalg.norm(n,axis=1,keepdims=True)
        normals=n/np.where(ln<1e-9,1e-9,ln)
        print(f"[Loader] {len(v)} verts, {len(f)} faces")
        return {"v":v,"f":f,"n":normals}


# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 4 — SOFTWARE RENDERER
# ══════════════════════════════════════════════════════════════════════════════

class Renderer:
    FOV=55.; NEAR=0.1; FAR=100.

    def __init__(self, W=1280, H=720):
        self.W=W; self.H=H
        self.rx=20.; self.ry=0.; self.rz=0.
        self.scale=1.; self.px=0.; self.py=0.; self.zoom=6.
        self._t=0.; self._mesh=None
        self._grid=self._make_grid()

    def set_mesh(self, m): self._mesh=m
    def reset(self):
        self.rx=20.; self.ry=self.rz=0.
        self.scale=1.; self.px=self.py=0.; self.zoom=6.

    def apply(self, cmd: dict):
        self.rx    += cmd.get("rotate_x",0.)
        self.ry    += cmd.get("rotate_y",0.)
        self.rz    += cmd.get("rotate_z",0.)
        self.scale  = max(0.1, self.scale+cmd.get("scale",0.))
        self.px    += cmd.get("pan_x",0.)*0.05
        self.py    += cmd.get("pan_y",0.)*0.05
        self.zoom   = max(1.5,min(20., self.zoom-cmd.get("zoom",0.)*0.3))

    def render(self, dt: float) -> np.ndarray:
        self._t += dt
        frame = np.zeros((self.H, self.W, 3), dtype=np.uint8)
        self._draw_grid(frame)
        if self._mesh: self._draw_mesh(frame)
        self._scanlines(frame)
        self._bloom(frame)
        return frame

    def _mvp(self):
        eye=np.array([self.px,self.py,self.zoom])
        V=_look_at(eye,np.array([self.px,self.py,0.]),np.array([0.,1.,0.]))
        P=_perspective(self.FOV,self.W/self.H,self.NEAR,self.FAR)
        M=_ry(self.ry)@_rx(self.rx)@_rz(self.rz)@_scale(self.scale)
        return P@V@M, M

    def _draw_mesh(self, frame):
        v,f,normals = self._mesh["v"], self._mesh["f"], self._mesh["n"]
        mvp, M = self._mvp()
        pts2d, depths = _project(v, mvp, self.W, self.H)
        M3=M[:3,:3]; wn=(M3@normals.T).T
        ln=np.linalg.norm(wn,axis=1,keepdims=True); wn/=np.where(ln<1e-9,1e-9,ln)
        light=np.array([0.4,0.8,0.6]); light/=np.linalg.norm(light)
        cam=np.array([0.,0.,1.])
        dot_cam=wn@cam
        visible=dot_cam>0.
        fd=(depths[f[:,0]]+depths[f[:,1]]+depths[f[:,2]])/3.
        order=np.argsort(-fd[visible])
        vis=np.where(visible)[0][order]
        for fi in vis:
            fc=f[fi]
            if depths[fc[0]]<0 or depths[fc[1]]<0 or depths[fc[2]]<0: continue
            p0,p1,p2=pts2d[fc[0]],pts2d[fc[1]],pts2d[fc[2]]
            poly=np.array([[p0,p1,p2]],dtype=np.int32)
            ndotl=max(0.,float(wn[fi]@light))
            fres =(1.-min(1.,dot_cam[fi]))**2.*0.5
            br   =min(1., 0.15+ndotl*0.75+fres)
            B=int(255*br); G=int(185*br); R=int(20*br)
            cv2.fillPoly(frame, poly, (B//5,G//6,R//4))
            cv2.polylines(frame, poly, True,
                          (min(255,int(B*1.3)), min(255,int(G*1.2)), R),
                          1, cv2.LINE_AA)

    def _make_grid(self):
        lines=[]; sz=6; step=0.75; y=-2.
        for xi in np.arange(-sz,sz+step,step):
            lines.append((np.array([xi,y,-sz]),np.array([xi,y,sz])))
            lines.append((np.array([-sz,y,xi]),np.array([sz,y,xi])))
        return lines

    def _draw_grid(self, frame):
        mvp,_=self._mvp()
        for p0w,p1w in self._grid:
            px,dz=_project(np.array([p0w,p1w]),mvp,self.W,self.H)
            if dz[0]<0 or dz[1]<0: continue
            dist=max(abs(p0w[0]),abs(p0w[2]))
            a=max(8,int(50-dist*6))
            cv2.line(frame,(int(px[0,0]),int(px[0,1])),(int(px[1,0]),int(px[1,1])),
                     (a,a//2,0),1,cv2.LINE_AA)

    def _scanlines(self, frame):
        off=int(self._t*60)%18
        for y in range(off,self.H,18):
            cv2.line(frame,(0,y),(self.W,y),(15,8,0),1)

    def _bloom(self, frame):
        b=frame[:,:,0].astype(np.float32)
        bright=np.clip(b-160,0,255).astype(np.uint8)
        if bright.max()<10: return
        bl=cv2.GaussianBlur(bright,(0,0),8)
        glow=np.zeros_like(frame,dtype=np.float32)
        glow[:,:,0]=bl*1.2; glow[:,:,1]=bl*0.6; glow[:,:,2]=bl*0.05
        np.clip(frame.astype(np.float32)+glow,0,255,out=glow)
        np.copyto(frame,glow.astype(np.uint8))


# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 5 — HAND TRACKER  (MediaPipe Tasks API — works with 0.10+)
# ══════════════════════════════════════════════════════════════════════════════

class _Landmarker(Protocol):
    def detect_for_video(self, image: Any, timestamp_ms: int) -> Any: ...
    def close(self) -> None: ...


class HandTracker:
    """
    Uses the new mediapipe.tasks HandLandmarker API (mediapipe >= 0.10).
    Runs in VIDEO mode (synchronous per-frame), so no callback thread needed.
    """

    def __init__(self, max_hands: int = 2, model_path: str = ""):
        self.cap: Optional[cv2.VideoCapture] = None
        self.running = False
        self._landmarker: Optional[_Landmarker] = None
        self._model_path = model_path
        self._max_hands  = max_hands
        self._frame_ts   = 0        # monotonic timestamp in ms for VIDEO mode

    def start(self, camera_index: int = 0) -> bool:
        if self.running:
            return True
        landmarker: Optional[_Landmarker] = None
        cap: Optional[cv2.VideoCapture] = None
        try:
            # Build landmarker in VIDEO mode (synchronous, frame-by-frame)
            opts = HandLandmarkerOptions(
                base_options       = BaseOptions(model_asset_path=self._model_path),
                running_mode       = RunningMode.VIDEO,
                num_hands          = self._max_hands,
                min_hand_detection_confidence = 0.6,
                min_hand_presence_confidence  = 0.5,
                min_tracking_confidence       = 0.5,
            )
            landmarker = HandLandmarker.create_from_options(opts)
            print("[HandTracker] Landmarker created")

            cap = cv2.VideoCapture(camera_index)
            if not cap.isOpened():
                print(f"[HandTracker] Cannot open camera {camera_index}")
                return False

            self._landmarker = landmarker
            self.cap         = cap
            self.running     = True
            self._frame_ts  = 0
            print(f"[HandTracker] Camera {camera_index} started")
            return True

        except Exception as e:
            print(f"[HandTracker] start() error: {e}")
            import traceback; traceback.print_exc()
            return False
        finally:
            if not self.running:
                self.cap = None
                self._landmarker = None
                if cap is not None:
                    cap.release()
                if landmarker is not None:
                    landmarker.close()

    def stop(self):
        self.running = False
        cap, self.cap = self.cap, None
        landmarker, self._landmarker = self._landmarker, None
        try:
            if cap is not None:
                cap.release()
        finally:
            if landmarker is not None:
                landmarker.close()
        print("[HandTracker] Stopped")

    def update(self) -> dict:
        """Capture one frame and return detected hands as structured dicts."""
        result = {"hands": [], "frame": None, "success": False}
        if not self.running or not self.cap or not self._landmarker:
            return result

        ok, frame = self.cap.read()
        if not ok or frame is None:
            return result

        frame = cv2.flip(frame, 1)                          # mirror view
        rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Convert to mediapipe Image
        mp_img = MpImage(image_format=ImageFormat.SRGB, data=rgb)

        # Increment timestamp (VIDEO mode needs strictly increasing ms)
        self._frame_ts += 33   # ~30 fps equivalent

        try:
            det = self._landmarker.detect_for_video(mp_img, self._frame_ts)
        except Exception as e:
            print(f"[HandTracker] detect error: {e}")
            return result

        result["success"] = True
        result["frame"]   = frame

        for i, lm_list in enumerate(det.hand_landmarks):
            # lm_list: List[NormalizedLandmark]  (21 points)
            lms = [{"x": lm.x, "y": lm.y, "z": lm.z} for lm in lm_list]

            # Handedness
            side = "Unknown"
            if i < len(det.handedness) and det.handedness[i]:
                side = det.handedness[i][0].category_name  # "Left" or "Right"

            # Palm centre (wrist + 4 MCP joints)
            pids = [0,5,9,13,17]
            pc = {
                "x": float(np.mean([lms[j]["x"] for j in pids])),
                "y": float(np.mean([lms[j]["y"] for j in pids])),
                "z": float(np.mean([lms[j]["z"] for j in pids])),
            }

            result["hands"].append({
                "side": side, "landmarks": lms,
                "palm_center": pc, "wrist": lms[0]
            })

            # Draw landmarks manually on the frame (BGR)
            H, W = frame.shape[:2]
            # Draw connections
            CONNECTIONS = [
                (0,1),(1,2),(2,3),(3,4),         # thumb
                (0,5),(5,6),(6,7),(7,8),          # index
                (0,9),(9,10),(10,11),(11,12),      # middle
                (0,13),(13,14),(14,15),(15,16),    # ring
                (0,17),(17,18),(18,19),(19,20),    # pinky
                (5,9),(9,13),(13,17),              # palm
            ]
            for a,b in CONNECTIONS:
                ax,ay = int(lms[a]["x"]*W), int(lms[a]["y"]*H)
                bx,by = int(lms[b]["x"]*W), int(lms[b]["y"]*H)
                cv2.line(frame,(ax,ay),(bx,by),(0,180,255),2)
            for lm in lms:
                cx,cy = int(lm["x"]*W), int(lm["y"]*H)
                cv2.circle(frame,(cx,cy),4,(255,220,0),-1)

        return result

    def __del__(self):
        try:
            self.stop()
        except Exception as e:
            print(f"[HandTracker] cleanup error: {e}")


# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 6 — GESTURE DETECTOR + MAPPER
# ══════════════════════════════════════════════════════════════════════════════

class GestureDetector:
    PINCH = 0.07

    def classify(self, hands):
        res = dict(single=None, hand=None, multi=None, hands=hands,
                   pinch_d=None, two_d=None, two_a=None)
        if not hands: return res
        lm = hands[0]["landmarks"]
        pd = np.linalg.norm([lm[4]["x"]-lm[8]["x"], lm[4]["y"]-lm[8]["y"]])
        res["pinch_d"] = pd; res["hand"] = hands[0]
        if pd < self.PINCH:      res["single"] = "PINCH"
        elif self._open(lm):     res["single"] = "OPEN_PALM"
        elif self._fist(lm):     res["single"] = "FIST"
        else:                    res["single"] = "POINT"
        if len(hands) >= 2:
            c1=np.array([hands[0]["palm_center"]["x"],hands[0]["palm_center"]["y"]])
            c2=np.array([hands[1]["palm_center"]["x"],hands[1]["palm_center"]["y"]])
            d=float(np.linalg.norm(c1-c2)); res["two_d"]=d
            w1=np.array([hands[0]["wrist"]["x"],hands[0]["wrist"]["y"]])
            w2=np.array([hands[1]["wrist"]["x"],hands[1]["wrist"]["y"]])
            res["two_a"]=float(np.degrees(np.arctan2(*(w2-w1)[::-1])))
            res["multi"]="TWO_SPREAD" if d>0.4 else ("TWO_CLOSE" if d<0.15 else "TWO_ROTATE")
        return res

    def _open(self, lm):
        pairs=[(8,5),(12,9),(16,13),(20,17)]
        return sum(lm[t]["y"]<lm[m]["y"] for t,m in pairs)>=3
    def _fist(self, lm):
        wy=lm[0]["y"]
        return sum(lm[t]["y"]>wy-0.05 for t in [4,8,12,16,20])>=4


class GestureMapper:
    ROT=150.; PAN=2.; ZOM=6.; SCL=2.5; R2=80.; A=0.4

    def __init__(self):
        self._pp=self._ppd=self._p2d=self._p2a=None
        self._sdx=self._sdy=self._szm=self._ssc=self._srt=0.

    def map(self, gr):
        cmd=dict(action="IDLE",rotate_x=0.,rotate_y=0.,rotate_z=0.,
                 pan_x=0.,pan_y=0.,zoom=0.,scale=0.)
        hands=gr["hands"]; single=gr["single"]; multi=gr["multi"]
        hand=gr["hand"]; pd=gr["pinch_d"]; td=gr["two_d"]; ta=gr["two_a"]

        if multi and len(hands)>=2:
            cmd["action"]=multi
            if multi in("TWO_SPREAD","TWO_CLOSE"):
                d=self._d2d(td); s=self._ema(self._ssc,d*self.SCL)
                self._ssc=s; cmd["scale"]=s
            else:
                d=self._d2a(ta); r=self._ema(self._srt,d*self.R2)
                self._srt=r; cmd["rotate_z"]=r
            self._r1(); return cmd

        if hand is None: self._ra(); return cmd
        palm=np.array([hand["palm_center"]["x"],hand["palm_center"]["y"]])
        dx,dy=self._dp(palm)

        if single=="PINCH":
            cmd["action"]="PINCH_ZOOM"
            z=self._ema(self._szm,self._dpd(pd)*self.ZOM); self._szm=z; cmd["zoom"]=z
        elif single=="OPEN_PALM":
            cmd["action"]="PAN"
            sx=self._ema(self._sdx,dx*self.PAN); sy=self._ema(self._sdy,dy*self.PAN)
            self._sdx,self._sdy=sx,sy; cmd["pan_x"]=sx; cmd["pan_y"]=-sy
        else:
            cmd["action"]="ROTATE"
            rx=self._ema(self._sdy,dy*self.ROT); ry=self._ema(self._sdx,dx*self.ROT)
            self._sdx,self._sdy=ry,rx; cmd["rotate_x"]=rx; cmd["rotate_y"]=ry

        self._pp=palm; self._p2d=td; self._p2a=ta
        return cmd

    def _dp(self,p):
        if self._pp is None: self._pp=p; return 0.,0.
        d=p-self._pp; self._pp=p; return float(d[0]),float(d[1])
    def _dpd(self,d):
        if d is None: return 0.
        if self._ppd is None: self._ppd=d; return 0.
        v=self._ppd-d; self._ppd=d; return v
    def _d2d(self,d):
        if d is None: return 0.
        if self._p2d is None: self._p2d=d; return 0.
        v=d-self._p2d; self._p2d=d; return v
    def _d2a(self,a):
        if a is None: return 0.
        if self._p2a is None: self._p2a=a; return 0.
        v=a-self._p2a
        if v>180: v-=360
        if v<-180: v+=360
        self._p2a=a; return v
    def _ema(self,p,v): return p*(1-self.A)+v*self.A
    def _r1(self): self._pp=self._ppd=None; self._sdx=self._sdy=self._szm=0.
    def _ra(self): self._r1(); self._p2d=self._p2a=None; self._ssc=self._srt=0.


# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 7 — HUD
# ══════════════════════════════════════════════════════════════════════════════

_NEON=(255,185,20); _DIM=(120,60,8); _WHITE=(220,220,220)
_BG=(18,8,3); _BTN=(35,15,4); _BHOV=(80,40,8)
_FONT=cv2.FONT_HERSHEY_SIMPLEX

class _Btn:
    def __init__(self,label,x,y,w,h,cb):
        self.label=label; self.rect=(x,y,w,h); self.cb=cb; self.hov=False
    def hit(self,mx,my):
        x,y,w,h=self.rect; return x<=mx<=x+w and y<=my<=y+h
    def draw(self,frame):
        x,y,w,h=self.rect
        cv2.rectangle(frame,(x,y),(x+w,y+h),_BHOV if self.hov else _BTN,-1)
        cv2.rectangle(frame,(x,y),(x+w,y+h),_NEON,1)
        tw,th=cv2.getTextSize(self.label,_FONT,0.45,1)[0]
        cv2.putText(frame,self.label,(x+(w-tw)//2,y+(h+th)//2),_FONT,0.45,_NEON,1,cv2.LINE_AA)

class HUD:
    BAR=40; BW=138; BH=28; BY=6

    def __init__(self,W,H,on_load,on_reset,on_webcam,on_fs):
        self.W=W; self.H=H
        self.fps=0.; self.gesture="--"; self.status="Load a model (L)"
        self._thumb=None
        gap=8; bx=215
        self.btns=[
            _Btn("LOAD MODEL", bx,                  self.BY,self.BW,self.BH,on_load),
            _Btn("RESET VIEW", bx+self.BW+gap,      self.BY,self.BW,self.BH,on_reset),
            _Btn("WEBCAM OFF", bx+(self.BW+gap)*2,  self.BY,self.BW,self.BH,on_webcam),
            _Btn("FULLSCREEN", bx+(self.BW+gap)*3,  self.BY,self.BW,self.BH,on_fs),
        ]
        self._wb=self.btns[2]

    def set_fps(self,v):      self.fps=v
    def set_gesture(self,v):  self.gesture=v
    def set_status(self,v):   self.status=v
    def set_thumb(self,f):    self._thumb=f
    def set_webcam(self,on):
        self._wb.label="WEBCAM ON " if on else "WEBCAM OFF"

    def mouse(self,x,y,click):
        for b in self.btns:
            b.hov=b.hit(x,y)
            if click and b.hov: b.cb()

    def draw(self,frame):
        cv2.rectangle(frame,(0,0),(self.W,self.BAR),_BG,-1)
        cv2.line(frame,(0,self.BAR),(self.W,self.BAR),_NEON,1)
        cv2.putText(frame,"VEXA 3D GESTURE VIEWER",(8,26),_FONT,0.65,_NEON,1,cv2.LINE_AA)
        for b in self.btns: b.draw(frame)
        fps_s=f"FPS {self.fps:.0f}"
        tw=cv2.getTextSize(fps_s,_FONT,0.55,1)[0][0]
        cv2.putText(frame,fps_s,(self.W-tw-10,26),_FONT,0.55,_DIM,1,cv2.LINE_AA)
        by=self.H-32
        cv2.rectangle(frame,(0,by),(self.W,self.H),_BG,-1)
        cv2.line(frame,(0,by),(self.W,by),_DIM,1)
        gs=f"GESTURE: {self.gesture}"
        tw=cv2.getTextSize(gs,_FONT,0.55,1)[0][0]
        cv2.putText(frame,gs,((self.W-tw)//2,self.H-10),_FONT,0.55,_NEON,1,cv2.LINE_AA)
        cv2.putText(frame,self.status,(8,self.H-10),_FONT,0.45,_WHITE,1,cv2.LINE_AA)
        hints="L:Load  R:Reset  W:Webcam  F:Fullscreen  Q:Quit"
        tw2=cv2.getTextSize(hints,_FONT,0.35,1)[0][0]
        cv2.putText(frame,hints,(self.W-tw2-8,self.H-10),_FONT,0.35,_DIM,1,cv2.LINE_AA)
        if self._thumb is not None:
            tw2,th2=240,155; m=8
            x=self.W-tw2-m; y=self.BAR+m
            t=cv2.resize(self._thumb,(tw2,th2))
            roi=frame[y:y+th2,x:x+tw2]
            frame[y:y+th2,x:x+tw2]=cv2.addWeighted(roi,0.15,t,0.85,0)
            cv2.rectangle(frame,(x-1,y-1),(x+tw2,y+th2),_NEON,1)
            cv2.putText(frame,"CAM",(x+4,y+14),_FONT,0.45,_NEON,1,cv2.LINE_AA)


# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 8 — FILE PICKER
# ══════════════════════════════════════════════════════════════════════════════

def open_file_dialog(cb: Callable[[Optional[str]],None]):
    def _run():
        try:
            import tkinter as tk
            from tkinter import filedialog
            r=tk.Tk(); r.withdraw(); r.lift(); r.attributes("-topmost",True)
            p=filedialog.askopenfilename(
                title="Load 3D Model",
                filetypes=[("3D Models","*.obj *.stl"),("OBJ","*.obj"),
                           ("STL","*.stl"),("All","*.*")])
            r.destroy(); cb(p if p else None)
        except Exception as e:
            print(f"[Picker] {e}"); cb(None)
    threading.Thread(target=_run,daemon=True).start()


# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 9 — MAIN APP
# ══════════════════════════════════════════════════════════════════════════════

class VexaApp:
    WIN  = "Vexa 3D Gesture Viewer"
    W, H = 1280, 720
    CAM_EVERY = 2

    def __init__(self, model_path: str):
        self.renderer = Renderer(self.W, self.H)
        self.loader   = ModelLoader()
        self.tracker  = HandTracker(max_hands=2, model_path=model_path)
        self.detector = GestureDetector()
        self.mapper   = GestureMapper()

        self.hud = HUD(self.W, self.H,
                       on_load   = self._req_load,
                       on_reset  = self._reset,
                       on_webcam = self._toggle_cam,
                       on_fs     = self._toggle_fs)

        self._running  = True
        self._webcam   = False
        self._fs       = False
        self._fn       = 0
        self._pending  = None
        self._load_results: queue.Queue[Optional[str]] = queue.Queue()
        self._loading  = False
        self._gesture  = "--"
        self._drag     = False
        self._dlast    = (0,0)
        self._ft=time.perf_counter(); self._ff=0; self._fps=0.

        cv2.namedWindow(self.WIN, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(self.WIN, self.W, self.H)
        cv2.setMouseCallback(self.WIN, self._mouse)
        self.hud.set_status("Ready — press L to load a model")
        print("Vexa 3D ready.  Press L to load a model.")

    def run(self):
        prev=time.perf_counter()
        try:
            while self._running:
                now=time.perf_counter(); dt=now-prev; prev=now
                self._ff+=1
                if now-self._ft>=0.5:
                    self._fps=self._ff/(now-self._ft); self._ff=0; self._ft=now
                self.hud.set_fps(self._fps)
                try:
                    selected_path = self._load_results.get_nowait()
                except queue.Empty:
                    pass
                else:
                    self._loading=False
                    if selected_path:
                        self._pending=selected_path
                        self.hud.set_status(f"Loading: {os.path.basename(selected_path)}")
                    else:
                        self.hud.set_status("Cancelled.")
                if self._pending:
                    self._do_load(self._pending); self._pending=None
                if self._webcam:
                    self._fn+=1
                    if self._fn%self.CAM_EVERY==0: self._gestures()
                frame=self.renderer.render(dt)
                self.hud.set_gesture(self._gesture)
                self.hud.draw(frame)
                cv2.imshow(self.WIN,frame)
                k=cv2.waitKey(1)&0xFF
                if k in(ord('q'),27):     self._running=False
                elif k==ord('l'):         self._req_load()
                elif k==ord('r'):         self._reset()
                elif k==ord('w'):         self._toggle_cam()
                elif k==ord('f'):         self._toggle_fs()
                if cv2.getWindowProperty(self.WIN,cv2.WND_PROP_VISIBLE)<1:
                    self._running=False
        finally:
            self._shutdown()

    def _gestures(self):
        d=self.tracker.update()
        if not d["success"]:
            self.hud.set_thumb(None)
            self.mapper.map(self.detector.classify([]))
            self._gesture="NO HAND"
            return
        self.hud.set_thumb(d["frame"])
        gr=self.detector.classify(d["hands"])
        cmd=self.mapper.map(gr)
        self._gesture=gr.get("multi") or gr.get("single") or "NO HAND"
        self.renderer.apply(cmd)

    def _mouse(self,ev,x,y,flags,_):
        click=(ev==cv2.EVENT_LBUTTONDOWN)
        self.hud.mouse(x,y,click)
        BAR=self.hud.BAR
        if ev==cv2.EVENT_LBUTTONDOWN and y>BAR:
            self._drag=True; self._dlast=(x,y)
        elif ev==cv2.EVENT_MOUSEMOVE and self._drag:
            dx=x-self._dlast[0]; dy=y-self._dlast[1]
            self.renderer.ry+=dx*0.4; self.renderer.rx+=dy*0.4
            self._dlast=(x,y)
        elif ev==cv2.EVENT_LBUTTONUP:
            self._drag=False
        elif ev==cv2.EVENT_MOUSEWHEEL:
            self.renderer.zoom=max(1.5,min(20.,self.renderer.zoom-(1. if flags>0 else -1.)))

    def _req_load(self):
        if self._loading: return
        self._loading=True; self.hud.set_status("Opening file picker…")
        open_file_dialog(self._load_results.put)

    def _do_load(self,path):
        m=self.loader.load(path)
        if m:
            self.renderer.set_mesh(m); self.renderer.reset()
            self.hud.set_status(f"Loaded: {os.path.basename(path)}")
        else:
            self.hud.set_status("ERROR: could not load model.")

    def _reset(self):
        self.renderer.reset(); self.hud.set_status("View reset.")

    def _toggle_cam(self):
        if not self._webcam:
            if self.tracker.start(0):
                self._webcam=True; self.hud.set_webcam(True)
                self.hud.set_status("Webcam ON — show your hand(s)")
            else:
                self.hud.set_status("ERROR: cannot open webcam.")
        else:
            self.tracker.stop(); self._webcam=False
            self.hud.set_webcam(False); self.hud.set_thumb(None)
            self._gesture="--"; self.hud.set_status("Webcam OFF.")

    def _toggle_fs(self):
        self._fs=not self._fs
        prop=cv2.WINDOW_FULLSCREEN if self._fs else cv2.WINDOW_NORMAL
        cv2.setWindowProperty(self.WIN,cv2.WND_PROP_FULLSCREEN,prop)
        self.hud.set_status("Fullscreen ON" if self._fs else "Fullscreen OFF")

    def _shutdown(self):
        try:
            self.tracker.stop()
        finally:
            cv2.destroyAllWindows()
        print("Bye.")


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("="*52)
    print("  VEXA 3D GESTURE VIEWER")
    print("  OpenCV · MediaPipe 0.10+ · NumPy")
    print("="*52)
    try:
        model_path = ensure_model()   # download hand_landmarker.task if needed
        VexaApp(model_path).run()
    except KeyboardInterrupt:
        print("\nInterrupted.")
    except Exception as e:
        import traceback; traceback.print_exc(); sys.exit(1)