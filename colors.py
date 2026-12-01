"""Turns data/team_colors.csv into docs/colors.js (school-color badges for both sports' pages)."""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

HELPERS = r"""
(function () {
  const C = window.TEAM_COLORS;
  const hex = h => { h = (h || "").replace("#", ""); return h.length === 6 ? h : null; };
  const lum = h => { const n = [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16) / 255)
    .map(v => v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
    return 0.2126 * n[0] + 0.7152 * n[1] + 0.0722 * n[2]; };
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  // Primary color for the badge and row stripe; falls back to the secondary if the primary is near-white.
  window.teamColor = name => {
    const t = C[name]; if (!t) return null;
    let p = hex(t[1]), s = hex(t[2]);
    if (p && lum(p) > 0.8 && s && lum(s) < 0.8) [p, s] = [s, p];
    return p ? "#" + p : null;
  };
  // Round badge: school abbreviation on its primary color, ringed in its secondary color.
  window.badge = name => {
    const t = C[name];
    if (!t) return `<span class="badge badge-none" aria-hidden="true"></span>`;
    let p = hex(t[1]) || "777777", s = hex(t[2]);
    if (lum(p) > 0.8 && s && lum(s) < 0.8) [p, s] = [s, p];
    const ink = lum(p) > 0.4 ? "#111" : "#fff";
    const ring = s && s !== p ? "#" + s : "transparent";
    const ab = t[0].length > 4 ? t[0].slice(0, 4) : t[0];
    return `<span class="badge${ab.length > 3 ? " badge-sm" : ""}" aria-hidden="true" style="background:#${p};color:${ink};box-shadow:0 0 0 2px ${ring}">${esc(ab)}</span>`;
  };
  // Team name with its badge in front.
  window.teamLabel = name => `<span class="tl">${window.badge(name)}<span>${esc(name)}</span></span>`;
})();
"""


def write_colors():
    with open(os.path.join(HERE, "data", "team_colors.csv"), newline="", encoding="utf-8") as f:
        data = {r["team"]: [r["abbreviation"], r["primary_color"], r.get("secondary_color", "")]
                for r in csv.DictReader(f) if r.get("team")}
    with open(os.path.join(HERE, "docs", "colors.js"), "w") as f:
        f.write("window.TEAM_COLORS = " + json.dumps(data, separators=(",", ":")) + ";\n" + HELPERS)
    return len(data)


if __name__ == "__main__":
    print(f"Wrote docs/colors.js ({write_colors()} teams)")
