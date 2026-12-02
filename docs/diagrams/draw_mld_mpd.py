"""Dessine le MLD et le MPD de GameScope (docs/img/mld.png, docs/img/mpd.png).

Les deux schémas sont générés à partir du script réel de création de la base
(database/init/01_schema.sql) : ils ne peuvent pas diverger du MPD exécuté.

- MLD : tables, clé primaire soulignée, clé étrangère précédée de « # », liens.
- MPD : en plus, types PostgreSQL, contraintes (NN, UQ, CK) et index secondaires.

Usage : python docs/diagrams/draw_mld_mpd.py
"""
from __future__ import annotations

import re
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "database" / "init" / "01_schema.sql"
IMG = ROOT / "docs" / "img"
BLUE, DARK, RED, GREY = "#3D85C6", "#0B5394", "#990000", "#555555"

# Disposition : nom de table -> (x gauche, y haut)
LAYOUT = {
    "developer": (0, 30), "game_developer": (9.5, 30),
    "genre": (0, 25), "game_genre": (9.5, 25),
    "category": (0, 20), "game_category": (9.5, 20),
    "tag": (0, 15), "game_tag": (9.5, 15),
    "operating_system": (0, 9.6), "game_os": (9.5, 9.6),
    "publisher": (0, 4.2), "game_publisher": (9.5, 4.2),
    "game_review_stats_2021": (19, 35.5),
    "game": (19, 28.5),
    "review": (28.5, 30), "author": (38, 33), "language": (38, 25),
    "sale": (28.5, 17), "platform": (38, 14),
    "api_user": (28.5, 3.2), "rgpd_log": (38, 3.2),
}


def parse_schema() -> dict:
    sql = re.sub(r"--[^\n]*", "", SCHEMA.read_text(encoding="utf-8"))
    tables = {}
    for name, body in re.findall(r"CREATE TABLE (\w+)\s*\((.*?)\);", sql, re.S):
        cols, pk = [], []
        parts, depth, cur = [], 0, ""
        for ch in body:  # découpe sur les virgules de premier niveau
            depth += ch == "("
            depth -= ch == ")"
            if ch == "," and depth == 0:
                parts.append(cur); cur = ""
            else:
                cur += ch
        parts.append(cur)
        for p in (x.strip() for x in parts if x.strip()):
            if p.startswith("PRIMARY KEY"):
                pk += [c.strip() for c in re.search(r"\((.*)\)", p).group(1).split(",")]
                continue
            if p.startswith("UNIQUE"):
                continue
            m = re.match(r"(\w+)\s+(\w+(?:\s*\([\d,\s]+\))?)(.*)", p)
            col, typ, rest = m.group(1), re.sub(r"\s+", "", m.group(2)), m.group(3)
            ref = re.search(r"REFERENCES (\w+)", rest)
            cols.append({
                "name": col, "type": typ,
                "pk": "PRIMARY KEY" in rest, "fk": ref.group(1) if ref else None,
                "nn": "NOT NULL" in rest, "uq": "UNIQUE" in rest, "ck": "CHECK" in rest,
            })
        for c in cols:
            c["pk"] = c["pk"] or c["name"] in pk
        tables[name] = cols
    indexes = re.findall(r"CREATE INDEX (\w+)\s+ON (\w+) \((\w+)\)", sql)
    return tables, indexes


def draw(physical: bool) -> Path:
    tables, indexes = parse_schema()
    idx_cols = {(t, c) for _, t, c in indexes}
    row_h, w = 0.62, 6.4 if not physical else 7.6
    fig, ax = plt.subplots(figsize=(34, 25))
    ax.set_xlim(-0.5, 38 + w + 0.5)
    ax.set_ylim(-3.5, 39)
    ax.axis("off")
    boxes = {}
    for name, (x, y) in LAYOUT.items():
        cols = tables[name]
        h = 0.9 + row_h * len(cols) + 0.2
        boxes[name] = (x, y - h, w, h)
        ax.add_patch(FancyBboxPatch((x, y - h), w, h, boxstyle="round,pad=0,rounding_size=0.08",
                                    fc="white", ec=DARK, lw=2, zorder=3))
        ax.add_patch(FancyBboxPatch((x, y - 0.9), w, 0.9, boxstyle="round,pad=0,rounding_size=0.08",
                                    fc=BLUE, ec=DARK, lw=2, zorder=4))
        ax.text(x + w / 2, y - 0.45, name, ha="center", va="center", color="white",
                fontsize=13, fontweight="bold", zorder=5)
        for i, c in enumerate(cols):
            ty = y - 0.9 - 0.1 - row_h * (i + 0.5)
            label = ("#" if c["fk"] else "") + c["name"]
            t = ax.text(x + 0.2, ty, label, va="center", fontsize=11.5, zorder=5,
                        fontweight="bold" if c["pk"] else "normal",
                        color=RED if c["fk"] and not c["pk"] else "black")
            if c["pk"]:  # identifiant souligné
                fig.canvas.draw()
                bb = t.get_window_extent().transformed(ax.transData.inverted())
                ax.plot([bb.x0, bb.x1], [bb.y0 - 0.02, bb.y0 - 0.02], color="black", lw=1, zorder=5)
            if physical:
                flags = [f for f, k in (("PK", "pk"), ("NN", "nn"), ("UQ", "uq"), ("CK", "ck")) if c[k]]
                if (name, c["name"]) in idx_cols:
                    flags.append("IX")
                ax.text(x + w - 0.2, ty, f"{c['type']}  {' '.join(flags)}", va="center", ha="right",
                        fontsize=10, color=GREY, family="monospace", zorder=5)

    def anchor(src, dst):
        sx, sy, sw, sh = boxes[src]; dx, dy, dw, dh = boxes[dst]
        scx, dcx = sx + sw / 2, dx + dw / 2
        if abs(scx - dcx) < 1:  # l'une au-dessus de l'autre
            return (scx, sy + sh if dy > sy else sy), (dcx, dy if dy > sy else dy + dh)
        p1 = (sx + sw, sy + sh / 2) if dcx > scx else (sx, sy + sh / 2)
        p2 = (dx, dy + dh / 2) if dcx > scx else (dx + dw, dy + dh / 2)
        return p1, p2

    for name, cols in tables.items():
        for c in cols:
            if c["fk"] and name in boxes and c["fk"] in boxes:
                (x1, y1), (x2, y2) = anchor(name, c["fk"])
                ax.annotate("", xy=(x2, y2), xytext=(x1, y1), zorder=2,
                            arrowprops=dict(arrowstyle="-|>", color=GREY, lw=1.4, mutation_scale=16))
    title = ("MPD GameScope (PostgreSQL 17) - types, contraintes : PK clé primaire, NN NOT NULL, UQ UNIQUE, "
             "CK CHECK, IX index secondaire ; flèche = clé étrangère"
             if physical else
             "MLD GameScope - clé primaire soulignée, #clé étrangère (en rouge si elle n'est pas aussi clé primaire) ; "
             "flèche = référence vers la table cible")
    ax.text(-0.3, 38.5, title, fontsize=15, color="#444444", va="top")
    ax.text(28.5, 3.6, "Tables hors domaine métier (API, conformité RGPD)", fontsize=12, color=GREY, style="italic")
    out = IMG / ("mpd.png" if physical else "mld.png")
    fig.savefig(out, dpi=110, bbox_inches="tight")
    plt.close(fig)
    return out


if __name__ == "__main__":
    for physical in (False, True):
        print(draw(physical))
