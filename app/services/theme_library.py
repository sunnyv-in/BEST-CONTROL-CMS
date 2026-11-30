"""Named theme library stored in the existing website-settings JSON document."""
from uuid import uuid4
from app.services.website_settings import palette, design_colors, valid_hex, contrast_with_white

COLOR_KEYS=("accent_color","navbar_color","secondary_color","background_color","footer_color")
MAX_THEMES=12

def current_colors(data):
    accent,nav,paper=palette(data)
    extra=design_colors(data)
    return dict(zip(COLOR_KEYS,(accent,nav,extra["secondary"],paper,extra["footer"])))

def validate_colors(values):
    colors={key:values.get(key) for key in COLOR_KEYS}
    if not all(valid_hex(v) for v in colors.values()):
        raise ValueError("Enter five valid #RRGGBB colors.")
    colors={k:v.lower() for k,v in colors.items()}
    paper=contrast_with_white(colors["background_color"])
    accent=contrast_with_white(colors["accent_color"])
    if paper>1.35 or accent<5 or accent<4.5*paper or contrast_with_white(colors["footer_color"])<5:
        raise ValueError("Use a light page background and sufficiently dark primary and footer colors for readable text.")
    return colors

def theme_library(payload):
    raw=payload.get("custom_themes",[]) if isinstance(payload,dict) else []
    if not isinstance(raw,list):
        return []
    result=[]
    seen=set()
    for item in raw[:MAX_THEMES]:
        if not isinstance(item,dict):
            continue
        name=item.get("name")
        ident=item.get("id")
        if not isinstance(name,str) or not name.strip() or len(name)>60 or not isinstance(ident,str) or len(ident)!=32 or any(c not in "0123456789abcdef" for c in ident) or ident in seen:
            continue
        try:
            colors=validate_colors(item.get("colors") if isinstance(item.get("colors"),dict) else {})
        except ValueError:
            continue
        result.append(dict(id=ident,name=name,colors=colors))
        seen.add(ident)
    return result

def change_library(payload, action, values):
    """Return a fresh payload; applying a theme never modifies homepage content."""
    updated=dict(payload)
    items=theme_library(payload)
    if action=="save":
        name=str(values.get("theme_name","")).strip()
        if not name or len(name)>60:
            raise ValueError("Enter a theme name of 1–60 characters.")
        if len(items)>=MAX_THEMES:
            raise ValueError("You can save up to 12 themes. Delete one before creating another.")
        if any(item["name"].casefold()==name.casefold() for item in items):
            raise ValueError("A theme with this name already exists. Choose a different name.")
        colors=validate_colors(values)
        items.append(dict(id=uuid4().hex,name=name,colors=colors))
        updated.update(colors,theme="custom")
    elif action in ("apply","delete"):
        ident=values.get("theme_id")
        selected=next((item for item in items if item["id"]==ident),None)
        if selected is None:
            raise ValueError("Saved theme not found.")
        if action=="apply":
            updated.update(selected["colors"],theme="custom")
        else:
            items=[item for item in items if item["id"]!=ident]
    else:
        raise ValueError("Unknown theme action.")
    updated["custom_themes"]=items
    return updated
