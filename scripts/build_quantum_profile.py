#!/usr/bin/env python3
"""Generate the "QUANTUM MATRIX 3D" GitHub profile visuals.

Every asset is a self-contained animated SVG (CSS + SMIL, zero JavaScript,
zero external fonts) in assets/quantum/ so GitHub renders it natively.
Live GitHub REST + GraphQL data is automatically refreshed every 6 hours
by .github/workflows/neo-profile.yml.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import random
import subprocess
import urllib.request
from html import escape
from pathlib import Path

USER = os.environ.get("PROFILE_USER", "Sivanesanbalu")
OUT = Path(__file__).resolve().parent.parent / "assets" / "quantum"
OUT.mkdir(parents=True, exist_ok=True)

SANS = "'Inter','Segoe UI','Helvetica Neue',Arial,sans-serif"
MONO = "'JetBrains Mono','SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace"

# Obsidian Quantum Matrix palette
BG = "#030712"
CARD = "#0b1120"
BORDER = "#1e293b"
INK = "#f8fafc"
MUTED = "#94a3b8"
EMERALD = "#10b981"
MINT = "#34d399"
CYAN = "#06b6d4"
SKY = "#22d3ee"
GOLD = "#f59e0b"
AMBER = "#fbbf24"
INDIGO = "#6366f1"

LANG_COLORS = {
    "Python": "#3572A5",
    "TypeScript": "#3178c6",
    "JavaScript": "#f1e05a",
    "HTML": "#e34c26",
    "Jupyter Notebook": "#DA5B0B",
    "C++": "#f34b7d",
    "CSS": "#663399",
    "Shell": "#89e051",
}


def svg(w: int, h: int, body: str, style: str = "", label: str = "") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
        f"<style>text{{font-family:{SANS}}}.m{{font-family:{MONO}}}{style}</style>{body}</svg>"
    )


def write(name: str, content: str) -> None:
    (OUT / name).write_text(content, encoding="utf-8")
    print(f"wrote assets/quantum/{name} ({len(content):,} bytes)")


def t(x, y, s, size=14, fill=INK, weight=400, anchor="start", cls="", extra=""):
    c = f' class="{cls}"' if cls else ""
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
        f'text-anchor="{anchor}"{c} {extra}>{escape(s)}</text>'
    )


def wrap(s: str, n: int) -> list[str]:
    out, cur = [], ""
    for w in s.split():
        if len(cur) + len(w) + 1 > n:
            if cur:
                out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return out + ([cur] if cur else [])


# ─────────────────────────────────────────────────────── 3D ENGINE ──
def rx(p, a):
    x, y, z = p
    c, s_ = math.cos(a), math.sin(a)
    return (x, y * c - z * s_, y * s_ + z * c)


def ry(p, a):
    x, y, z = p
    c, s_ = math.cos(a), math.sin(a)
    return (x * c + z * s_, y, -x * s_ + z * c)


def rz(p, a):
    x, y, z = p
    c, s_ = math.cos(a), math.sin(a)
    return (x * c - y * s_, x * s_ + y * c, z)


def proj(p, cx, cy, f=440.0):
    k = f / (f + p[2])
    return cx + p[0] * k, cy + p[1] * k, k


def icosphere(subdiv=1):
    r5 = 1 / math.sqrt(5)
    v = [(0, -1, 0), (0, 1, 0)]
    v += [(2 * r5 * math.cos(math.radians(72 * i)), -r5, 2 * r5 * math.sin(math.radians(72 * i))) for i in range(5)]
    v += [(2 * r5 * math.cos(math.radians(72 * i + 36)), r5, 2 * r5 * math.sin(math.radians(72 * i + 36))) for i in range(5)]
    A, B = (lambda i: 2 + i % 5), (lambda i: 7 + i % 5)
    faces = []
    for i in range(5):
        faces += [(0, A(i), A(i + 1)), (1, B(i + 1), B(i)), (A(i), B(i), A(i + 1)), (A(i + 1), B(i), B(i + 1))]
    for _ in range(subdiv):
        cache, nf = {}, []

        def mid(a, b):
            key = (min(a, b), max(a, b))
            if key not in cache:
                m = [(v[a][j] + v[b][j]) / 2 for j in range(3)]
                n = math.sqrt(sum(c * c for c in m))
                v.append(tuple(c / n for c in m))
                cache[key] = len(v) - 1
            return cache[key]

        for a, b, c in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = nf
    edges = sorted({(min(a, b), max(a, b)) for f in faces for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0]))})
    return v, edges


def torus_mesh(R=1.0, r=0.38, nu=16, nv=8):
    verts, edges = [], []
    for i in range(nu):
        u = 2 * math.pi * i / nu
        cu, su = math.cos(u), math.sin(u)
        for j in range(nv):
            v = 2 * math.pi * j / nv
            cv, sv = math.cos(v), math.sin(v)
            verts.append(((R + r * cv) * cu, r * sv, (R + r * cv) * su))
            idx = i * nv + j
            edges.append((idx, ((i + 1) % nu) * nv + j))
            edges.append((idx, i * nv + (j + 1) % nv))
    return verts, edges


CUBE_V = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
CUBE_E = [(a, b) for a in range(8) for b in range(a + 1, 8) if sum(CUBE_V[a][i] != CUBE_V[b][i] for i in range(3)) == 1]
OCTA_V = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
OCTA_E = [(a, b) for a in range(6) for b in range(a + 1, 6) if OCTA_V[a] != tuple(-c for c in OCTA_V[b])]
TETRA_V = [(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)]
TETRA_E = [(a, b) for a in range(4) for b in range(a + 1, 4)]
ICO0_V, ICO0_E = icosphere(0)
ICO1_V, ICO1_E = icosphere(1)
TORUS_V, TORUS_E = torus_mesh(1.0, 0.36, 14, 6)


def wire3d(verts, edges, cx, cy, size, sym, frames, dur, tilt, color, node_color=None, node_r=0.0,
           width=1.4, f=440.0, spin=ry):
    fr = []
    for i in range(frames + 1):
        ang = sym * i / frames
        fr.append([proj(tuple(c * size for c in rx(spin(p, ang), tilt)), cx, cy, f) + (rx(spin(p, ang), tilt)[2],) for p in verts])
    kt = ";".join(f"{i / frames:.4f}" for i in range(frames + 1))
    out = []

    def anim(attr, vals):
        return f'<animate attributeName="{attr}" values="{";".join(vals)}" keyTimes="{kt}" dur="{dur}s" repeatCount="indefinite"/>'

    for a, b in edges:
        xa = [f"{fr[i][a][0]:.1f}" for i in range(frames + 1)]
        ya = [f"{fr[i][a][1]:.1f}" for i in range(frames + 1)]
        xb = [f"{fr[i][b][0]:.1f}" for i in range(frames + 1)]
        yb = [f"{fr[i][b][1]:.1f}" for i in range(frames + 1)]
        op = [f"{max(.10, min(0.95, .52 - (fr[i][a][3] + fr[i][b][3]) / 2 * .45)):.2f}" for i in range(frames + 1)]
        out.append(
            f'<line stroke="{color}" stroke-width="{width}" stroke-linecap="round" '
            f'x1="{xa[0]}" y1="{ya[0]}" x2="{xb[0]}" y2="{yb[0]}" stroke-opacity="{op[0]}">'
            + anim("x1", xa) + anim("y1", ya) + anim("x2", xb) + anim("y2", yb) + anim("stroke-opacity", op) + "</line>"
        )
    if node_r:
        for k in range(len(verts)):
            xs = [f"{fr[i][k][0]:.1f}" for i in range(frames + 1)]
            ys = [f"{fr[i][k][1]:.1f}" for i in range(frames + 1)]
            rs = [f"{node_r * fr[i][k][2] ** 2:.2f}" for i in range(frames + 1)]
            op = [f"{max(.15, min(1, .65 - fr[i][k][3] * .5)):.2f}" for i in range(frames + 1)]
            out.append(
                f'<circle fill="{node_color or color}" cx="{xs[0]}" cy="{ys[0]}" r="{rs[0]}">'
                + anim("cx", xs) + anim("cy", ys) + anim("r", rs) + anim("opacity", op) + "</circle>"
            )
    return "".join(out)


def iso_bar(cx: float, cy: float, w: float, d: float, h: float,
            top_col: str, left_col: str, right_col: str,
            stroke_col: str = "", beacon: bool = False, delay: float = 0.0) -> str:
    dx, dy = w * 0.866, w * 0.5
    lx, ly = d * 0.866, d * 0.5
    p_f, p_r, p_l = (cx, cy), (cx + dx, cy - dy), (cx - lx, cy - ly)
    t_f, t_r, t_l = (p_f[0], p_f[1] - h), (p_r[0], p_r[1] - h), (p_l[0], p_l[1] - h)
    t_b = (cx + dx - lx, cy - dy - ly - h)

    def pts(ps):
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in ps)

    st = f' stroke="{stroke_col}" stroke-width="0.6" stroke-opacity="0.6"' if stroke_col else ""
    out = [
        f'<polygon points="{pts([t_l, t_f, p_f, p_l])}" fill="{left_col}"{st}/>',
        f'<polygon points="{pts([t_f, t_r, p_r, p_f])}" fill="{right_col}"{st}/>',
        f'<polygon points="{pts([t_b, t_r, t_f, t_l])}" fill="{top_col}"{st}/>',
    ]
    if beacon and h > 16:
        bx, by = (t_b[0] + t_f[0]) / 2, (t_b[1] + t_f[1]) / 2
        out.append(
            f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="2.2" fill="#ffffff">'
            f'<animate attributeName="opacity" values="1;.2;1" dur="1.8s" begin="{delay:.2f}s" repeatCount="indefinite"/></circle>'
        )
    return "".join(out)


# ───────────────────────────────────────────────────────── 1. HERO ──
def hero_quantum() -> str:
    W, H = 1200, 440
    rnd = random.Random(42)
    b = [f"""<defs>
<radialGradient id="au1" cx=".78" cy=".42" r=".55"><stop offset="0" stop-color="{EMERALD}" stop-opacity=".22"/><stop offset=".6" stop-color="{CYAN}" stop-opacity=".08"/><stop offset="1" stop-color="{BG}" stop-opacity="0"/></radialGradient>
<radialGradient id="au2" cx=".18" cy=".25" r=".45"><stop offset="0" stop-color="{INDIGO}" stop-opacity=".18"/><stop offset="1" stop-color="{BG}" stop-opacity="0"/></radialGradient>
<linearGradient id="titleG" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#ffffff"/><stop offset=".45" stop-color="{MINT}"/><stop offset=".8" stop-color="{SKY}"/><stop offset="1" stop-color="#ffffff"/></linearGradient>
<linearGradient id="gridF" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{EMERALD}" stop-opacity=".0"/><stop offset="1" stop-color="{EMERALD}" stop-opacity=".18"/></linearGradient>
<filter id="glow" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<clipPath id="hc"><rect width="{W}" height="{H}" rx="20"/></clipPath>
</defs><g clip-path="url(#hc)">
<rect width="{W}" height="{H}" fill="{BG}"/>
<rect width="{W}" height="{H}" fill="url(#au1)"/>
<rect width="{W}" height="{H}" fill="url(#au2)"/>"""]

    # Subtle perspective floor grid at bottom
    HZ = 310
    b.append(f'<rect x="0" y="{HZ}" width="{W}" height="{H - HZ}" fill="url(#gridF)"/>')
    for k in range(-12, 13):
        b.append(f'<line x1="{600 + k * 24}" y1="{HZ}" x2="{600 + k * 115}" y2="{H}" stroke="{EMERALD}" stroke-opacity=".14"/>')
    for i in range(5):
        b.append(f'<line class="hgl" x1="0" y1="{HZ}" x2="{W}" y2="{HZ}" stroke="{SKY}" stroke-opacity=".25" style="animation-delay:-{i * 0.7:.1f}s"/>')

    # Ambient stars
    for _ in range(55):
        x, y, r = rnd.uniform(20, W - 20), rnd.uniform(20, HZ - 10), rnd.choice([0.7, 1.0, 1.4])
        b.append(f'<circle class="tw" cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="#e2e8f0" style="animation-duration:{rnd.uniform(2.5, 5.5):.1f}s;animation-delay:-{rnd.uniform(0, 4):.1f}s"/>')

    # Right-side 3D Quantum Torus + Nested Icosphere Core
    CX, CY = 935, 215
    b.append(f'<circle cx="{CX}" cy="{CY}" r="145" fill="url(#au1)"/>')
    b.append('<g class="float3d">'
             + wire3d(TORUS_V, TORUS_E, CX, CY, 118, 2 * math.pi / 14, 18, 7.0, 0.55, CYAN, None, 0.0, 0.9)
             + wire3d(ICO1_V, ICO1_E, CX, CY, 68, 2 * math.pi / 5, 20, 6.0, -0.35, MINT, "#ffffff", 2.0, 1.1)
             + wire3d(OCTA_V, OCTA_E, CX, CY, 34, math.pi, 20, 4.0, 0.45, AMBER, AMBER, 2.4, 1.3, spin=rz)
             + '</g>')

    # Left-side Typography & Animated Role Ticker
    b.append(f'<circle cx="64" cy="52" r="5" fill="{MINT}"><animate attributeName="opacity" values="1;.25;1" dur="1.5s" repeatCount="indefinite"/></circle>')
    b.append(t(78, 57, "QUANTUM ARCHITECT // COIMBATORE, IN", 12, MINT, 700, cls="m", extra='letter-spacing="2.2"'))
    b.append(t(60, 148, "SIVANESAN B", 66, "url(#titleG)", 900, extra='letter-spacing="-1.5" filter="url(#glow)"'))
    b.append(t(62, 186, "AI Engineer · Autonomous Multi-Agent Architect · IEEE '25 Author", 20, "#cbd5e1", 500))

    roles = [
        "▸ LangGraph & Durable Multi-Agent Swarms",
        "▸ Low-Latency Voice AI & Real-Time Telephony",
        "▸ Eco-Transformers: -58% CO₂ & +56% Inference Speed",
        "▸ Air-Gapped Edge RAG & Computer Vision",
    ]
    cyc = 3.4 * len(roles)
    cw = 16 * 0.6
    for i, role in enumerate(roles):
        wid = len(role) * cw + 8
        s, e1, e2, e3 = (i * 3.4) / cyc, (i * 3.4 + 1.0) / cyc, (i * 3.4 + 2.8) / cyc, (i * 3.4 + 3.3) / cyc
        kt = ";".join(f"{k:.4f}" for k in sorted({0, s, e1, e2, e3, 1}))
        vals = {0: 0, s: 0, e1: wid, e2: wid, e3: 0, 1: 0}
        vs = ";".join(f"{vals[k]:.1f}" for k in sorted({0, s, e1, e2, e3, 1}))
        b.append(f'<clipPath id="qr{i}"><rect x="62" y="218" height="32" width="0"><animate attributeName="width" values="{vs}" keyTimes="{kt}" dur="{cyc}s" repeatCount="indefinite"/></rect></clipPath>')
        b.append(f'<text class="m" x="62" y="240" font-size="16" fill="{AMBER}" clip-path="url(#qr{i})">{escape(role)}</text>')

    # Status pills inside hero
    pills = [("GENAI EXEC @ NUNES", MINT), ("IEEE ICNGCS '25", SKY), ("OPEN TO COLLAB", AMBER)]
    px = 62
    for lbl, col in pills:
        pw = len(lbl) * 7.2 + 24
        b.append(f'<rect x="{px}" y="284" width="{pw:.0f}" height="28" rx="14" fill="{CARD}" stroke="{col}" stroke-opacity=".55"/>'
                 + t(round(px + pw / 2), 302, lbl, 11, col, 700, "middle", "m"))
        px += pw + 12

    b.append(t(62, 412, f"github.com/{USER}", 12, MUTED, 500, cls="m"))
    b.append(t(1140, 412, "3D ENGINE v3.0 · AUTO-SYNCED", 12, EMERALD, 600, "end", "m"))
    b.append(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="20" fill="none" stroke="{BORDER}" stroke-width="1.5"/></g>')

    style = f"""
.tw{{animation:tw 3.5s ease-in-out infinite}}@keyframes tw{{50%{{opacity:.15}}}}
.hgl{{animation:hgl 3.5s cubic-bezier(.5,0,1,.5) infinite}}@keyframes hgl{{from{{transform:translateY(0);opacity:0}}20%{{opacity:.6}}to{{transform:translateY({H - HZ}px);opacity:.9}}}}
.float3d{{animation:fl3 6s ease-in-out infinite}}@keyframes fl3{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-10px)}}}}
"""
    return svg(W, H, "".join(b), style, "Sivanesan B — Quantum Matrix 3D Hero")


# ──────────────────────────────────────────── 2. 3D STACK HELIX ──
def stack_helix_3d() -> str:
    W, H = 1200, 380
    b = [f"""<defs>
<filter id="glow" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="{CARD}" stroke="{BORDER}"/>
{t(32, 38, "01 // 3D NEURAL STACK HELIX & EXECUTION CORE", 13, MINT, 700, cls="m", extra='letter-spacing="2"')}
<line x1="600" y1="60" x2="600" y2="345" stroke="{BORDER}" stroke-dasharray="4 4"/>"""]

    # Left: 3D Rotating Double Helix of Tech Nodes
    CX, CY = 300, 210
    nodes = [
        ("Python", CYAN), ("PyTorch", AMBER), ("LangGraph", MINT), ("FAISS", SKY),
        ("Whisper", MINT), ("Vapi", INDIGO), ("Next.js", INK), ("FastAPI", CYAN),
        ("PostgreSQL", SKY), ("Docker", AMBER),
    ]
    N = 48
    kt = ";".join(f"{i / N:.4f}" for i in range(N + 1))
    back, front = [], []
    R_X, Y_SPAN = 165, 220

    for idx, (name, col) in enumerate(nodes):
        y0 = CY - Y_SPAN / 2 + idx * (Y_SPAN / (len(nodes) - 1))
        phase = idx * 0.65
        fr = []
        for i in range(N + 1):
            ang = phase + 2 * math.pi * i / N
            px3 = R_X * math.cos(ang)
            pz3 = R_X * math.sin(ang)
            x2, y2, k = proj((px3, y0 - CY, pz3), CX, CY, 520.0)
            fr.append((x2, y2, k, pz3))
        tr = ";".join(f"{x:.1f} {y:.1f}" for x, y, _, _ in fr)
        sc = ";".join(f"{k ** 1.4:.3f}" for _, _, k, _ in fr)
        vis_f = ";".join("1" if p[3] <= 0 else "0" for p in fr)
        vis_b = ";".join("0" if p[3] <= 0 else ".45" for p in fr)
        pw = len(name) * 7.2 + 22
        pill = (
            f'<rect x="{-pw / 2:.1f}" y="-12" width="{pw:.1f}" height="24" rx="12" fill="{BG}" stroke="{col}" stroke-width="1.4"/>'
            + t(0, 4, name, 12, INK, 600, "middle")
        )
        mv = (
            f'<g><animateTransform attributeName="transform" type="translate" values="{tr}" keyTimes="{kt}" dur="14s" repeatCount="indefinite"/>'
            f'<g><animateTransform attributeName="transform" type="scale" values="{sc}" keyTimes="{kt}" dur="14s" repeatCount="indefinite"/>{pill}</g></g>'
        )
        back.append(f'<g><animate attributeName="opacity" values="{vis_b}" keyTimes="{kt}" calcMode="discrete" dur="14s" repeatCount="indefinite"/>{mv}</g>')
        front.append(f'<g filter="url(#glow)"><animate attributeName="opacity" values="{vis_f}" keyTimes="{kt}" calcMode="discrete" dur="14s" repeatCount="indefinite"/>{mv}</g>')

    b.append(f'<line x1="{CX}" y1="78" x2="{CX}" y2="342" stroke="{EMERALD}" stroke-opacity=".25" stroke-width="2"/>')
    b += back
    b.append(wire3d(ICO0_V, ICO0_E, CX, CY, 44, 2 * math.pi / 5, 20, 6.0, 0.35, EMERALD, "#ffffff", 2.0, 1.0))
    b += front

    # Right: Clean Architecture & Career Execution Timeline
    stages = [
        ("B.TECH · AI & DATA SCIENCE", "Kumaraguru College of Technology", "FOUNDATION", CYAN),
        ("INNOVATION ENGINEER TRAINEE", "Forge Innovation & Ventures", "JAN–JUL 2025", SKY),
        ("IEEE ICNGCS '25 PUBLISHED", "Eco-Transformers: -58% CO₂ · +56% Speed", "RESEARCH", AMBER),
        ("GENAI EXEC & FDE", "Nunes Instruments · Production Agent Fleets", "AUG 2026 → NOW", MINT),
    ]
    for i, (title, sub, tag, col) in enumerate(stages):
        sy = 78 + i * 70
        b.append(
            f'<rect x="632" y="{sy}" width="534" height="56" rx="12" fill="#ffffff" fill-opacity=".025" stroke="{col}" stroke-opacity=".35"/>'
            f'<rect x="632" y="{sy}" width="4" height="56" rx="2" fill="{col}"/>'
            + t(650, sy + 24, title, 14, INK, 700)
            + t(650, sy + 44, sub, 12, MUTED, 400)
            + f'<rect x="1038" y="{sy + 16}" width="112" height="22" rx="11" fill="{col}" fill-opacity=".14" stroke="{col}" stroke-opacity=".5"/>'
            + t(1094, sy + 31, tag, 10, col, 700, "middle", "m")
        )
    return svg(W, H, "".join(b), "", "3D Neural Stack Helix and Engineering Execution Core")


# ──────────────────────────────────────────────────── 3. FLAGSHIP 3D ──
PROJECTS = [
    ("voiceforge", "VoiceForge AI", "TypeScript", "#3178c6", "ACTIVE BUILD",
     "Multilingual voice-agent control plane: saved agents, call routing, recordings and provider telemetry.",
     ["Next.js", "Vapi", "PostgreSQL"], "VoiceForge-AI"),
    ("offline-rag", "Offline Voice RAG", "Python", "#3572A5", "100% OFFLINE",
     "Air-gapped warehouse voice assistant running on-device with Whisper STT, quantized Qwen LLM and FAISS.",
     ["Whisper", "Qwen", "FAISS"], "RAG-Offline-Inventory-Management-System"),
    ("job-agent", "AI Job Agent v2", "Python", "#3572A5", "MULTI-AGENT",
     "Autonomous multi-agent pipeline for job discovery, ATS resume intelligence and application tracking.",
     ["LangGraph", "Playwright", "LLM"], "ai-job-agent-v2"),
    ("book-ai", "Book AI Vision", "HTML", "#e34c26", "92% ACCURACY",
     "Visual book recognition service powered by fine-tuned ConvNeXt embeddings and FAISS similarity search.",
     ["ConvNeXt", "FAISS", "Vision"], "Book_AI_Backend"),
    ("linguabridge", "LinguaBridge AI", "TypeScript", "#3178c6", "PROTOTYPE",
     "Live Tamil / Hindi phone-call translation architecture with provider adapters and deterministic sims.",
     ["Speech", "Translation", "SIP"], "linguabridge-ai"),
    ("recruiter-cv", "AI Recruiter + CV", "JavaScript", "#f1e05a", "PROCTORED",
     "Conversational LLM technical interviews paired with 30 FPS BlazeFace gaze-tracking proctoring.",
     ["LLM", "BlazeFace", "Voice"], "AI_Recruiter_with_computer-vision"),
]


def project_card(p, idx: int, repo_map: dict | None = None) -> str:
    _, title, lang, lcol, status, desc, tags, repo_name = p
    W, H = 600, 240
    accent = [MINT, CYAN, AMBER, SKY, INDIGO, EMERALD][idx % 6]
    shapes = [
        (TORUS_V, TORUS_E, 2 * math.pi / 14),
        (ICO0_V, ICO0_E, 2 * math.pi / 5),
        (CUBE_V, CUBE_E, math.pi / 2),
        (OCTA_V, OCTA_E, math.pi),
        (TETRA_V, TETRA_E, 2 * math.pi / 3),
        (ICO1_V, ICO1_E, 2 * math.pi / 5),
    ]
    sv, se, ssym = shapes[idx % len(shapes)]
    live = (repo_map or {}).get(repo_name.lower())
    stars_str = f" · ★ {live['stargazers_count']}" if live and live.get("stargazers_count", 0) > 0 else ""

    b = [f"""<defs>
<radialGradient id="g{idx}" cx=".85" cy=".15" r=".75"><stop offset="0" stop-color="{accent}" stop-opacity=".18"/><stop offset="1" stop-color="{CARD}" stop-opacity="0"/></radialGradient>
<filter id="gl" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2.5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<rect x="8" y="8" width="{W - 16}" height="{H - 16}" rx="16" fill="{CARD}"/>
<rect x="8" y="8" width="{W - 16}" height="{H - 16}" rx="16" fill="url(#g{idx})"/>
<rect x="8" y="8" width="{W - 16}" height="{H - 16}" rx="16" fill="none" stroke="{accent}" stroke-opacity=".35"/>
<rect x="8" y="8" width="{W - 16}" height="{H - 16}" rx="16" fill="none" stroke="{accent}" stroke-width="2" stroke-dasharray="180 1440" filter="url(#gl)">
  <animate attributeName="stroke-dashoffset" from="0" to="-1620" dur="6.5s" begin="-{idx}s" repeatCount="indefinite"/>
</rect>
<circle cx="58" cy="60" r="28" fill="{BG}" stroke="{accent}" stroke-opacity=".4"/>
{wire3d(sv, se, 58, 60, 18, ssym, 16, 5.2 + idx * 0.3, 0.4, accent, "#ffffff", 1.3, 1.0)}
{t(100, 56, title, 22, INK, 800)}
<circle cx="106" cy="76" r="4.5" fill="{lcol}"/>{t(116, 80, lang + stars_str, 13, MUTED, 500)}"""]

    pw = len(status) * 7.4 + 22
    b.append(
        f'<rect x="{W - 28 - pw:.0f}" y="34" width="{pw:.0f}" height="24" rx="12" fill="{accent}" fill-opacity=".14" stroke="{accent}" stroke-opacity=".6"/>'
        + t(round(W - 28 - pw / 2), 50, status, 10.5, accent, 700, "middle", "m")
    )
    for i, ln in enumerate(wrap(desc, 64)[:3]):
        b.append(t(32, 118 + i * 21, ln, 14.5, "#cbd5e1", 400))

    tx = 32
    for tag in tags:
        tw = len(tag) * 7.2 + 20
        b.append(f'<rect x="{tx}" y="186" width="{tw:.0f}" height="24" rx="6" fill="{BG}" stroke="{BORDER}"/>'
                 + t(round(tx + tw / 2), 202, tag, 11.5, INK, 500, "middle", "m"))
        tx += tw + 8
    b.append(t(W - 30, 202, "open repo →", 12.5, accent, 700, "end", "m"))
    return svg(W, H, "".join(b), "", f"{title} — {desc}")


# ───────────────────────────────────────────────── 4. GITHUB API ──
def api(path: str):
    req = urllib.request.Request(f"https://api.github.com{path}", headers={"Accept": "application/vnd.github+json", "User-Agent": "quantum-profile"})
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except Exception:
        out = subprocess.check_output(["gh", "api", path.lstrip("/")], text=True, timeout=30)
        return json.loads(out)


def graphql(query: str, variables: dict):
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=payload,
            headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json", "User-Agent": "quantum-profile"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
            if "errors" in data:
                raise RuntimeError(f"GraphQL error: {data['errors']}")
            return data.get("data")
        except Exception:
            pass
    args = ["gh", "api", "graphql", "-f", f"query={query}"]
    for k, v in variables.items():
        args += ["-F", f"{k}={v}"]
    out = subprocess.check_output(args, text=True, timeout=30)
    data = json.loads(out)
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data.get("data")


def fetch_github_data():
    user = api(f"/users/{USER}")
    repos = []
    for page in range(1, 5):
        chunk = api(f"/users/{USER}/repos?per_page=100&page={page}&type=owner&sort=pushed")
        repos += chunk
        if len(chunk) < 100:
            break
    own = [r for r in repos if not r["fork"] and r["name"] != USER]
    repo_map = {r["name"].lower(): r for r in own}
    calendar = None
    try:
        gql = graphql(
            """query($login: String!) {
              user(login: $login) {
                contributionsCollection {
                  contributionCalendar {
                    totalContributions
                    weeks { contributionDays { date contributionCount } }
                  }
                }
              }
            }""",
            {"login": USER},
        )
        if gql and gql.get("user"):
            calendar = gql["user"]["contributionsCollection"]["contributionCalendar"]
    except Exception as exc:
        print(f"graphql calendar skipped: {exc}")
    return user, own, repo_map, calendar


# ──────────────────────────────────────────── 5. LIVE REPO RADAR ──
def radar_3d(own: list[dict]) -> str:
    W, H = 1200, 440
    latest = sorted(own, key=lambda r: r["pushed_at"], reverse=True)[:6]
    now = dt.datetime.now(dt.timezone.utc)
    accents = [MINT, CYAN, AMBER, SKY, INDIGO, EMERALD]
    shapes = [(CUBE_V, CUBE_E, math.pi / 2), (OCTA_V, OCTA_E, math.pi), (ICO0_V, ICO0_E, 2 * math.pi / 5)]

    b = [f"""<defs>
<filter id="glow" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="2.5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="{CARD}" stroke="{BORDER}"/>
<circle cx="34" cy="34" r="5" fill="{MINT}"><animate attributeName="opacity" values="1;.2;1" dur="1.4s" repeatCount="indefinite"/></circle>
{t(48, 39, "AUTO-SHIPPED RADAR // 6 LATEST REPOSITORIES", 13, MINT, 700, cls="m", extra='letter-spacing="2"')}
{t(1166, 39, "AUTO-SYNCED EVERY 6H", 11, MUTED, 500, "end", "m")}"""]

    for idx, r in enumerate(latest):
        col = accents[idx % len(accents)]
        sv, se, ssym = shapes[idx % 3]
        ci, ri = idx % 3, idx // 3
        cx0, cy0 = 28 + ci * 386, 62 + ri * 178
        cw, ch = 370, 162

        pushed = dt.datetime.fromisoformat(r["pushed_at"].replace("Z", "+00:00"))
        age_d = max(0, (now - pushed).days)
        age_lbl = "TODAY" if age_d == 0 else f"{age_d}D AGO"
        lang = r.get("language") or "Code"
        lcol = LANG_COLORS.get(lang, "#94a3b8")
        stars = r.get("stargazers_count", 0)
        desc = (r.get("description") or "Production AI & automation engineering repository.").strip()
        name = r["name"] if len(r["name"]) <= 22 else r["name"][:21] + "…"

        b.append(
            f'<rect x="{cx0}" y="{cy0}" width="{cw}" height="{ch}" rx="14" fill="{BG}" stroke="{col}" stroke-opacity=".38"/>'
            + wire3d(sv, se, cx0 + 40, cy0 + 46, 17, ssym, 16, 5.2 + idx * 0.4, 0.38, col, "#ffffff", 1.4, 1.0)
            + t(cx0 + 70, cy0 + 40, name, 15.5, INK, 800)
            + f'<circle cx="{cx0 + 76}" cy="{cy0 + 58}" r="4.5" fill="{lcol}"/>'
            + t(cx0 + 86, cy0 + 62, f"{lang}" + (f" · ★ {stars}" if stars else ""), 12, MUTED, 500)
            + f'<rect x="{cx0 + cw - 76}" y="{cy0 + 18}" width="60" height="20" rx="10" fill="{col}" fill-opacity=".14" stroke="{col}" stroke-opacity=".55"/>'
            + t(cx0 + cw - 46, cy0 + 32, age_lbl, 10, col, 700, "middle", "m")
        )
        for li, ln in enumerate(wrap(desc, 42)[:2]):
            b.append(t(cx0 + 20, cy0 + 98 + li * 19, ln, 12.5, "#cbd5e1", 400))
        b.append(t(cx0 + 20, cy0 + 144, f"github.com/{USER}/{r['name'][:26]}", 11, col, 500, cls="m"))

    return svg(W, H, "".join(b), "", f"Auto-synced 3D radar of {USER}'s 6 latest repositories")


# ──────────────────────────────────── 6. 3D ISOMETRIC SKYLINE ──
def skyline_3d(calendar: dict) -> str:
    W, H = 1200, 440
    weeks = calendar["weeks"]
    all_days = [d for w in weeks for d in w["contributionDays"]]
    total = calendar["totalContributions"]

    cur_streak = 0
    for d in reversed(all_days):
        if d["contributionCount"] > 0:
            cur_streak += 1
        elif cur_streak > 0:
            break
    if cur_streak == 0 and len(all_days) > 1:
        for d in reversed(all_days[:-1]):
            if d["contributionCount"] > 0:
                cur_streak += 1
            else:
                break

    best_streak, run, peak_day = 0, 0, ("", 0)
    for d in all_days:
        c = d["contributionCount"]
        if c > peak_day[1]:
            peak_day = (d["date"], c)
        if c > 0:
            run += 1
            best_streak = max(best_streak, run)
        else:
            run = 0

    show_weeks = weeks[-34:]
    max_c = max((d["contributionCount"] for w in show_weeks for d in w["contributionDays"]), default=1) or 1

    b = [f"""<defs>
<filter id="glow" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="3.5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="{CARD}" stroke="{BORDER}"/>
<circle cx="34" cy="34" r="5" fill="{MINT}"><animate attributeName="opacity" values="1;.2;1" dur="1.4s" repeatCount="indefinite"/></circle>
{t(48, 39, "3D ISOMETRIC CONTRIBUTION MATRIX (LAST 34 WEEKS)", 13, MINT, 700, cls="m", extra='letter-spacing="2"')}
{t(1166, 39, f"LIVE GRAPHQL · {len(show_weeks) * 7} DAYS", 11, MUTED, 500, "end", "m")}"""]

    ox, oy = 315, 102
    step, bar = 15.2, 12.0
    dx_s, dy_s = step * 0.866, step * 0.5

    def palette(c: int):
        if c == 0:
            return ("#111827", "#090d16", "#0d1322", "#1e293b", False)
        r = c / max_c
        if r < 0.25:
            return ("#065f46", "#022c22", "#047857", EMERALD, False)
        if r < 0.55:
            return ("#10b981", "#047857", "#059669", MINT, False)
        if r < 0.80:
            return ("#22d3ee", "#0e7490", "#0891b2", "#ffffff", True)
        return ("#fbbf24", "#b45309", "#d97706", "#ffffff", True)

    for wi, w in enumerate(show_weeks):
        for di, d in enumerate(w["contributionDays"]):
            c = d["contributionCount"]
            cx = ox + wi * dx_s - di * dx_s
            cy = oy + wi * dy_s + di * dy_s
            h = 3.5 if c == 0 else min(84.0, 8.0 + (c / max_c) ** 0.75 * 74.0)
            tc, lc, rc, sc, beacon = palette(c)
            b.append(iso_bar(cx, cy, bar, bar, h, tc, lc, rc, sc, beacon, delay=(wi * 0.08 + di * 0.13) % 2.0))

    hud = [
        (str(total), "YEAR CONTRIBUTIONS", MINT),
        (f"{cur_streak}d", "CURRENT STREAK", SKY),
        (f"{best_streak}d", "LONGEST STREAK", AMBER),
        (f"{peak_day[1]}", f"PEAK · {peak_day[0][5:]}" if peak_day[0] else "PEAK DAY", EMERALD),
    ]
    for i, (val, lab, col) in enumerate(hud):
        hx, hy = 870, 66 + i * 86
        b.append(
            f'<rect x="{hx}" y="{hy}" width="296" height="72" rx="12" fill="{BG}" stroke="{col}" stroke-opacity=".4"/>'
            f'<rect x="{hx}" y="{hy}" width="4" height="72" rx="2" fill="{col}"/>'
            + t(hx + 22, hy + 38, val, 28, col, 900, extra='filter="url(#glow)"')
            + t(hx + 22, hy + 58, lab, 11, MUTED, 700, cls="m", extra='letter-spacing="1.2"')
        )

    b.append(t(36, 414, "INTENSITY:", 11, MUTED, 600, cls="m"))
    for idx, (col, lbl) in enumerate([("#111827", "0"), ("#065f46", "LOW"), (EMERALD, "MED"), (SKY, "HIGH"), (AMBER, "PEAK")]):
        lx = 122 + idx * 68
        b.append(f'<rect x="{lx}" y="404" width="12" height="12" rx="3" fill="{col}" stroke="#ffffff" stroke-opacity=".2"/>'
                 + t(lx + 18, 414, lbl, 11, MUTED, 500, cls="m"))

    return svg(W, H, "".join(b), "", f"3D Isometric Contribution Matrix for {USER}: {total} contributions")


# ──────────────────────────────────────────── 7. TELEMETRY BAR ──
def telemetry_bar(user: dict, own: list[dict]) -> str:
    stars = sum(r["stargazers_count"] for r in own)
    langs: dict[str, int] = {}
    for r in own:
        if r["language"]:
            langs[r["language"]] = langs.get(r["language"], 0) + 1
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:6]
    created = dt.datetime.fromisoformat(user["created_at"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    days = (now - created).days
    month_ago = now - dt.timedelta(days=30)
    active = sum(1 for r in own if dt.datetime.fromisoformat(r["pushed_at"].replace("Z", "+00:00")) > month_ago)
    recent = [r["name"] for r in sorted(own, key=lambda r: r["pushed_at"], reverse=True)[:10]]

    W, H = 1200, 300
    b = [f"""<defs>
<filter id="glow" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<clipPath id="tk"><rect x="240" y="246" width="926" height="36"/></clipPath>
</defs>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="{CARD}" stroke="{BORDER}"/>
<circle cx="34" cy="34" r="5" fill="{MINT}"><animate attributeName="opacity" values="1;.2;1" dur="1.4s" repeatCount="indefinite"/></circle>
{t(48, 39, "LIVE GITHUB TELEMETRY", 13, MINT, 700, cls="m", extra='letter-spacing="2"')}
{t(1166, 39, "auto-refreshed " + now.strftime("%d %b %Y %H:%M UTC"), 11, MUTED, 400, "end", "m")}"""]

    tiles = [
        (str(len(own)), "PROJECTS", MINT),
        (str(stars), "STARS", AMBER),
        (str(active), "ACTIVE · 30D", SKY),
        (str(len(langs)), "LANGUAGES", INDIGO),
        (f"{days:,}", "DAYS ACTIVE", EMERALD),
    ]
    for i, (v, lab, col) in enumerate(tiles):
        x, y = 32 + i * 114, 64
        b.append(
            f'<rect x="{x}" y="{y}" width="102" height="156" rx="12" fill="{BG}" stroke="{col}" stroke-opacity=".38"/>'
            + t(x + 51, y + 78, v, 32, col, 900, "middle", extra='filter="url(#glow)"')
            + t(x + 51, y + 114, lab, 10, MUTED, 700, "middle", "m")
        )

    total = sum(n for _, n in top) or 1
    b.append(t(630, 80, "LANGUAGE DISTRIBUTION", 11.5, MUTED, 700, cls="m", extra='letter-spacing="1.5"'))
    for i, (lang, n) in enumerate(top):
        y = 102 + i * 22
        w = 310 * n / top[0][1]
        col = LANG_COLORS.get(lang, "#94a3b8")
        b.append(
            t(630, y + 10, lang, 12.5, INK, 600)
            + f'<rect x="790" y="{y}" width="310" height="12" rx="6" fill="{BG}" stroke="{BORDER}"/>'
            f'<rect x="790" y="{y}" height="12" rx="6" fill="{col}" width="0"><animate attributeName="width" from="0" to="{w:.0f}" begin="{.3 + i * .12:.2f}s" dur="1.1s" fill="freeze"/></rect>'
            + t(1166, y + 10, f"{100 * n / total:.0f}%", 11.5, MUTED, 600, "end", "m")
        )

    b.append(f'<line x1="32" y1="238" x2="1168" y2="238" stroke="{BORDER}"/>')
    b.append(t(32, 270, "▸ RECENTLY SHIPPED", 12, AMBER, 700, cls="m", extra='letter-spacing="1.5"'))
    ticker = "   ◆   ".join(recent) + "   ◆   "
    tw = len(ticker) * 12.5 * 0.6
    b.append(
        f'<g clip-path="url(#tk)"><g><animateTransform attributeName="transform" type="translate" from="0 0" to="-{tw:.0f} 0" dur="{max(20, tw / 42):.0f}s" repeatCount="indefinite"/>'
        + t(240, 270, ticker, 12.5, INK, 500, cls="m") + t(round(240 + tw), 270, ticker, 12.5, INK, 500, cls="m") + "</g></g>"
    )
    return svg(W, H, "".join(b), "", f"Live GitHub telemetry for {USER}")


# ──────────────────────────────────────────── 8. RESEARCH + FOOTER ──
def research_quantum() -> str:
    W, H = 1200, 220
    b = [f"""<defs>
<linearGradient id="rb" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{CARD}"/><stop offset="1" stop-color="#06201a"/></linearGradient>
<filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="url(#rb)" stroke="{EMERALD}" stroke-opacity=".45"/>
{t(34, 42, "IEEE ICNGCS 2025 · PUBLISHED RESEARCH · BEST FINAL YEAR PROJECT AWARD", 12, MINT, 700, cls="m", extra='letter-spacing="1.8"')}
{t(34, 86, "Eco-Transformers: Carbon-Efficient & Accelerated LLM Inference", 22, INK, 800)}
{t(34, 118, "Self-pruning and dynamic activation freezing mechanisms for transformer models — zero perplexity loss.", 15, "#cbd5e1", 400)}
{t(34, 178, "DOI: 10.1109/ICNGCS64900.2025.11183217  ·  Click to read on IEEE Xplore →", 13, SKY, 600, cls="m")}
<rect x="820" y="34" width="164" height="152" rx="14" fill="{BG}" stroke="{EMERALD}" stroke-opacity=".5"/>
{t(902, 92, "-58%", 42, MINT, 900, "middle", extra='filter="url(#glow)"')}
{t(902, 124, "CO₂ EMISSIONS", 11, MUTED, 700, "middle", "m")}
{t(902, 144, "gCO₂eq reduced", 11, EMERALD, 500, "middle")}
<rect x="1002" y="34" width="164" height="152" rx="14" fill="{BG}" stroke="{CYAN}" stroke-opacity=".5"/>
{t(1084, 92, "+56%", 42, SKY, 900, "middle", extra='filter="url(#glow)"')}
{t(1084, 124, "INFERENCE SPEED", 11, MUTED, 700, "middle", "m")}
{t(1084, 144, "forward-pass gain", 11, CYAN, 500, "middle")}"""]
    return svg(W, H, "".join(b), "", "Eco-Transformers IEEE 2025 Research: 58% lower CO2, 56% faster inference")


def footer_quantum() -> str:
    W, H = 1200, 140

    def wave(amp, y, col, op, dur, ph):
        pts = " ".join(f"L{x} {y + amp * math.sin(x / 1200 * 4 * math.pi + ph):.1f}" for x in range(0, 2401, 40))
        return (f'<path d="M0 {y} {pts} L2400 {H} L0 {H}Z" fill="{col}" fill-opacity="{op}">'
                f'<animateTransform attributeName="transform" type="translate" from="0 0" to="-1200 0" dur="{dur}s" repeatCount="indefinite"/></path>')

    body = (
        f'<rect width="{W}" height="{H}" rx="18" fill="{BG}"/>'
        + wave(10, 86, INDIGO, .25, 13, 0)
        + wave(12, 96, CYAN, .22, 9, 1.5)
        + wave(8, 108, EMERALD, .28, 7, 2.8)
        + t(600, 50, "Let's engineer autonomous systems that ship.", 24, INK, 800, "middle")
        + t(600, 76, "apsiva69@gmail.com  ·  github.com/Sivanesanbalu  ·  Coimbatore, India", 12.5, MUTED, 500, "middle", "m")
    )
    return svg(W, H, body, "", "Footer — Let's engineer autonomous systems that ship")


if __name__ == "__main__":
    write("hero-quantum.svg", hero_quantum())
    write("stack-helix-3d.svg", stack_helix_3d())
    write("research-quantum.svg", research_quantum())
    write("footer-quantum.svg", footer_quantum())

    repo_map = None
    try:
        user_data, own_repos, repo_map, calendar = fetch_github_data()
        write("telemetry-bar.svg", telemetry_bar(user_data, own_repos))
        write("radar-3d.svg", radar_3d(own_repos))
        if calendar:
            write("skyline-3d.svg", skyline_3d(calendar))
    except Exception as exc:
        print(f"live github data skipped: {exc}")

    for i, p in enumerate(PROJECTS):
        write(f"sys-{p[0]}.svg", project_card(p, i, repo_map))
