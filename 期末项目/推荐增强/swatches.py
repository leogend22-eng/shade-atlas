"""Render an approximate D65 sRGB swatch from the archived Lab median."""
from colour import features
import numpy as np

def swatch(code, query=False):
    data = features()
    desc = data['queries']['42_'+code] if query or code not in data['catalog'] else data['catalog'][code]
    L, a, b = desc['lab']
    y = (L+16)/116
    f = np.array([y+a/500, y, y-b/200])
    d = 6/29
    xyz = np.where(f>d, f**3, 3*d*d*(f-4/29))*[.95047,1,1.08883]
    rgb = np.clip(xyz @ np.array([[3.2404542,-.969266,.0556434],
                                   [-1.5371385,1.8760108,-.2040259],
                                   [-.4985314,.041556,1.0572252]]),0,1)
    v = np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
    return '#%02X%02X%02X' % tuple(np.rint(v*255).astype(int))

def card(code, query=False):
    hexcode = swatch(code, query)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="520" height="400" viewBox="0 0 520 400">
    <rect width="520" height="400" fill="#f8f3ee"/>
    <rect x="27" y="24" width="466" height="298" rx="16" fill="{hexcode}"/>
    <g font-family="Arial,sans-serif" font-size="22" fill="#513639">
      <text x="32" y="370" letter-spacing="3">{code}</text>
      <text x="488" y="370" text-anchor="end" letter-spacing="2">{hexcode}</text>
    </g></svg>"""

