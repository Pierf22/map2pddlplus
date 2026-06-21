#!/usr/bin/env python3
import os
import sys
import re
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

# ── DESIGN SYSTEM COLOR PALETTE ────────────────────────────────────────────────
COLOR_DARK_BG = RGBColor(17, 24, 39)      # Slate Dark 900 (for Title Slide / Code Slides)
COLOR_LIGHT_BG = RGBColor(249, 250, 251)  # Slate Light 50 (for Content Slides)
COLOR_TEXT_PRIMARY = RGBColor(31, 41, 55) # Slate Dark 800 (Primary text)
COLOR_TEXT_MUTED = RGBColor(75, 85, 99)   # Slate Medium 600 (Muted/body text)
COLOR_TEXT_LIGHT = RGBColor(255, 255, 255)# White
COLOR_ACCENT_BLUE = RGBColor(37, 99, 235) # Blue 600 (Accent color)
COLOR_ACCENT_LIGHT = RGBColor(239, 246, 255) # Blue 50 (Light accent background)
COLOR_CARD_BG = RGBColor(255, 255, 255)   # Card background white
COLOR_BORDER = RGBColor(229, 231, 235)    # Slate 200 (Divider/Border)
COLOR_CODE_BG = RGBColor(30, 30, 30)      # VS Code Dark background

COLOR_SUCCESS = RGBColor(16, 185, 129)     # Green 500
COLOR_WARNING = RGBColor(245, 158, 11)     # Yellow/Orange 500
COLOR_DANGER = RGBColor(239, 68, 68)       # Red 500

FONT_HEADER = "Trebuchet MS"
FONT_BODY = "Calibri"

def apply_background(slide, color):
    background = slide.background
    fill = background.fill
    fill.solid()
    fill.fore_color.rgb = color

def create_shape(slide, shape_type, left, top, width, height, fill_color, line_color=None, line_width=1):
    shape = slide.shapes.add_shape(shape_type, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if line_color:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_width)
    else:
        shape.line.fill.background()
    return shape

def add_slide_header(slide, title_text, category_text="URBAN TRAFFIC PLANNER"):
    # Category Tracker
    cat_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(11.7), Inches(0.3))
    tf_cat = cat_box.text_frame
    tf_cat.word_wrap = True
    p_cat = tf_cat.paragraphs[0]
    p_cat.text = category_text.upper()
    p_cat.font.name = FONT_BODY
    p_cat.font.size = Pt(10)
    p_cat.font.bold = True
    p_cat.font.color.rgb = COLOR_ACCENT_BLUE
    
    # Title
    title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.6), Inches(11.7), Inches(0.8))
    tf_title = title_box.text_frame
    tf_title.word_wrap = True
    p_title = tf_title.paragraphs[0]
    p_title.text = title_text
    p_title.font.name = FONT_HEADER
    p_title.font.size = Pt(28)
    p_title.font.bold = True
    p_title.font.color.rgb = COLOR_TEXT_PRIMARY

def add_bullet_list(text_frame, items, font_size=14, bold_first_word=True):
    for i, item in enumerate(items):
        if i == 0:
            p = text_frame.paragraphs[0]
        else:
            p = text_frame.add_paragraph()
        p.space_after = Pt(6)
        p.level = 0
        
        # Format bold first word or colon
        if bold_first_word and ":" in item:
            parts = item.split(":", 1)
            run1 = p.add_run()
            run1.text = parts[0] + ":"
            run1.font.bold = True
            run1.font.name = FONT_BODY
            run1.font.size = Pt(font_size)
            run1.font.color.rgb = COLOR_TEXT_PRIMARY
            
            run2 = p.add_run()
            run2.text = parts[1]
            run2.font.name = FONT_BODY
            run2.font.size = Pt(font_size)
            run2.font.color.rgb = COLOR_TEXT_MUTED
        else:
            run = p.add_run()
            run.text = item
            run.font.name = FONT_BODY
            run.font.size = Pt(font_size)
            run.font.color.rgb = COLOR_TEXT_MUTED

def add_pddl_code(tf, code_lines):
    tf.word_wrap = False
    p = tf.paragraphs[0]
    p.text = ""
    p.font.name = "Consolas"
    p.font.size = Pt(9.0)
    
    keywords = {
        "define", "domain", ":requirements", ":typing", ":fluents", ":time",
        ":negative-preconditions", ":types", ":predicates", ":functions",
        ":process", ":action", ":parameters", ":precondition", ":effect",
        "and", "not", "increase", "decrease", "assign", "*", "#t", "<", ">", ">=", "<="
    }
    
    for i, line in enumerate(code_lines):
        if i > 0:
            p = tf.add_paragraph()
            p.line_spacing = 1.15
        
        tokens = re.split(r'(\s+|\(|\))', line)
        for token in tokens:
            if not token:
                continue
            run = p.add_run()
            run.text = token
            run.font.name = "Consolas"
            run.font.size = Pt(9.0)
            
            if token in keywords or token.startswith(":"):
                run.font.color.rgb = RGBColor(86, 156, 214) # Light Blue Keyword
                run.font.bold = True
            elif token.startswith("?"):
                run.font.color.rgb = RGBColor(206, 145, 120) # Orange Variable
            elif token in ("(", ")"):
                run.font.color.rgb = RGBColor(212, 212, 212) # White Paren
            elif token.strip().startswith(";") or token.strip().startswith(";;"):
                run.font.color.rgb = RGBColor(106, 153, 85) # Green Comments
            else:
                run.font.color.rgb = RGBColor(156, 220, 254) # Light Blue Identifier

def main():
    prs = Presentation()
    # Widescreen 16:9 layout size
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6] # Blank slide
    
    # ── IMAGE PATHS ───────────────────────────────────────────────────────────
    image_dir = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/images"
    img1 = os.path.join(image_dir, "map_1_path.png")
    img2 = os.path.join(image_dir, "map_2_path.png")
    img3 = os.path.join(image_dir, "map_3_path.png")
    
    # =========================================================================
    # SLIDE 1: Title Slide (Dark Theme)
    # =========================================================================
    slide1 = prs.slides.add_slide(blank_layout)
    apply_background(slide1, COLOR_DARK_BG)
    
    # Geometric decorative accent bar
    create_shape(slide1, MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(2.2), Inches(0.15), Inches(3.1), COLOR_ACCENT_BLUE)
    
    title_box = slide1.shapes.add_textbox(Inches(1.2), Inches(2.0), Inches(11.0), Inches(2.0))
    tf1 = title_box.text_frame
    tf1.word_wrap = True
    p1 = tf1.paragraphs[0]
    p1.text = "Urban Traffic Planner"
    p1.font.name = FONT_HEADER
    p1.font.size = Pt(44)
    p1.font.bold = True
    p1.font.color.rgb = COLOR_TEXT_LIGHT
    
    p2 = tf1.add_paragraph()
    p2.text = "Continuous PDDL+ Planning & OSM Traffic Distribution Modeling"
    p2.font.name = FONT_HEADER
    p2.font.size = Pt(20)
    p2.font.color.rgb = COLOR_ACCENT_BLUE
    p2.space_before = Pt(12)
    
    meta_box = slide1.shapes.add_textbox(Inches(1.2), Inches(4.5), Inches(11.0), Inches(1.0))
    tf_meta = meta_box.text_frame
    p_meta = tf_meta.paragraphs[0]
    p_meta.text = "Mathematical Formulations, Network Dijkstra, and Scenario 1 Routing Analysis"
    p_meta.font.name = FONT_BODY
    p_meta.font.size = Pt(14)
    p_meta.font.color.rgb = COLOR_TEXT_MUTED
    
    # =========================================================================
    # SLIDE 2: PDDL+ Domain Concepts
    # =========================================================================
    slide2 = prs.slides.add_slide(blank_layout)
    apply_background(slide2, COLOR_LIGHT_BG)
    add_slide_header(slide2, "PDDL+ Domain Architecture for Traffic Routing", "DOMAIN MODEL")
    
    # Left Card: Static & Dynamic Fluents
    create_shape(slide2, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.6), Inches(5.6), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    left_title = slide2.shapes.add_textbox(Inches(1.1), Inches(1.8), Inches(5.0), Inches(0.5))
    left_title.text_frame.word_wrap = True
    p = left_title.text_frame.paragraphs[0]
    p.text = "Domain Architecture & Types"
    p.font.name = FONT_HEADER
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = COLOR_ACCENT_BLUE
    
    left_content = slide2.shapes.add_textbox(Inches(1.1), Inches(2.4), Inches(5.0), Inches(4.0))
    left_content.text_frame.word_wrap = True
    add_bullet_list(left_content.text_frame, [
        "PDDL+ Requirements: Equips the planner with typing, numeric fluents, continuous time (:time), and negative preconditions.",
        "Types Hierarchy: Defines streets as subtypes of node (street - node) and distinct vehicle objects (car) to track movement.",
        "Static Network Predicates: (adjacent ?u ?v) maps the physical topology of the road network (directed edges).",
        "Static Network Fluents: (distance ?u ?v) defines edge lengths in meters, while (speed-limit ?u ?v) defines congested speeds.",
        "Dynamic Car Fluents: (speed ?c) represents speed, (distance-moved ?c) tracks progress on current segment, and (total-distance ?c) aggregates total path distance."
    ])
    
    # Right Card: Actions and Processes
    create_shape(slide2, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.8), Inches(1.6), Inches(5.7), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    right_title = slide2.shapes.add_textbox(Inches(7.1), Inches(1.8), Inches(5.1), Inches(0.5))
    right_title.text_frame.word_wrap = True
    p = right_title.text_frame.paragraphs[0]
    p.text = "Continuous Time & Event Actions"
    p.font.name = FONT_HEADER
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = COLOR_ACCENT_BLUE
    
    right_content = slide2.shapes.add_textbox(Inches(7.1), Inches(2.4), Inches(5.1), Inches(4.0))
    right_content.text_frame.word_wrap = True
    add_bullet_list(right_content.text_frame, [
        "Continuous Processes: Handles non-instantaneous changes. tick-timer increases (global-timer) by #t. constant-motion updates (distance-moved) and (total-distance) by (* #t (speed ?c)) as time flows.",
        "drive-from-street action: Starts vehicle movement from stationary state (at ?c ?a). Initializes on-segment, speed, and segment-dist.",
        "drive-through-street action: Transitions vehicle from segment ?a to adjacent segment ?b when current segment is fully traversed (distance-moved >= segment-dist).",
        "stop-at-destination action: Stops the vehicle once the target goal node is reached, clearing moving and setting speed to 0."
    ])
    
    # =========================================================================
    # SLIDE 3: PDDL+ Code Snapshot (Dark Mode)
    # =========================================================================
    slide3 = prs.slides.add_slide(blank_layout)
    apply_background(slide3, COLOR_LIGHT_BG)
    add_slide_header(slide3, "PDDL+ Implementation Code Snippets", "SYNTAX SCREENSHOT")
    
    # Left Code Card: constant-motion process
    create_shape(slide3, MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.6), Inches(5.6), Inches(5.2), COLOR_CODE_BG)
    left_code_title = slide3.shapes.add_textbox(Inches(1.0), Inches(1.8), Inches(5.2), Inches(0.4))
    p = left_code_title.text_frame.paragraphs[0]
    p.text = ";; Continuous Motion Process"
    p.font.name = "Consolas"
    p.font.size = Pt(11)
    p.font.color.rgb = RGBColor(106, 153, 85)
    
    left_code_box = slide3.shapes.add_textbox(Inches(1.0), Inches(2.2), Inches(5.2), Inches(4.2))
    left_code_lines = [
        "(:process constant-motion",
        "  :parameters (?c - car)",
        "  :precondition (and",
        "    (moving ?c)",
        "    (< (distance-moved ?c)",
        "       (segment-dist ?c))",
        "  )",
        "  :effect (and",
        "    (increase (distance-moved ?c)",
        "              (* #t (speed ?c)))",
        "    (increase (total-distance ?c)",
        "              (* #t (speed ?c)))",
        "  )",
        ")"
    ]
    add_pddl_code(left_code_box.text_frame, left_code_lines)
    
    # Right Code Card: drive-through-street action
    create_shape(slide3, MSO_SHAPE.RECTANGLE, Inches(6.8), Inches(1.6), Inches(5.7), Inches(5.2), COLOR_CODE_BG)
    right_code_title = slide3.shapes.add_textbox(Inches(7.0), Inches(1.8), Inches(5.3), Inches(0.4))
    p = right_code_title.text_frame.paragraphs[0]
    p.text = ";; Transition Action between Segments"
    p.font.name = "Consolas"
    p.font.size = Pt(11)
    p.font.color.rgb = RGBColor(106, 153, 85)
    
    right_code_box = slide3.shapes.add_textbox(Inches(7.0), Inches(2.2), Inches(5.3), Inches(4.2))
    right_code_lines = [
        "(:action drive-through-street",
        "  :parameters (?c - car ?a - street ?b - node)",
        "  :precondition (and",
        "    (moving ?c)",
        "    (on-segment ?c ?a)",
        "    (adjacent ?a ?b)",
        "    (>= (distance-moved ?c)",
        "        (segment-dist ?c))",
        "  )",
        "  :effect (and",
        "    (not (on-segment ?c ?a))",
        "    (on-segment ?c ?b)",
        "    (assign (distance-moved ?c) 0)",
        "    (assign (speed ?c)",
        "            (speed-limit ?a ?b))",
        "    (assign (segment-dist ?c)",
        "            (distance ?a ?b))",
        "  )",
        ")"
    ]
    add_pddl_code(right_code_box.text_frame, right_code_lines)
    
    # =========================================================================
    # SLIDE 4: Traffic Generation from OSM POIs
    # =========================================================================
    slide4 = prs.slides.add_slide(blank_layout)
    apply_background(slide4, COLOR_LIGHT_BG)
    add_slide_header(slide4, "Traffic Generation from OpenStreetMap POIs", "TRAFFIC SOURCE GENERATION")
    
    # Three Columns (Diurnal, Nocturnal, H24)
    col_w = Inches(3.6)
    col_gap = Inches(0.4)
    start_x = Inches(0.8)
    
    # Column 1: Diurnal ☀️
    x1 = start_x
    create_shape(slide4, MSO_SHAPE.ROUNDED_RECTANGLE, x1, Inches(1.6), col_w, Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    col1_title = slide4.shapes.add_textbox(x1 + Inches(0.2), Inches(1.8), col_w - Inches(0.4), Inches(0.5))
    p = col1_title.text_frame.paragraphs[0]
    p.text = "☀️ Diurnal POIs"
    p.font.name = FONT_HEADER
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = COLOR_TEXT_PRIMARY
    
    col1_content = slide4.shapes.add_textbox(x1 + Inches(0.2), Inches(2.4), col_w - Inches(0.4), Inches(4.0))
    col1_content.text_frame.word_wrap = True
    add_bullet_list(col1_content.text_frame, [
        "Active Hours: Generate traffic primarily during daytime (06:00 - 22:00) with strong morning/afternoon spikes.",
        "Education: Schools (school, kindergarten) with critical peaks at 8-9 and 13-16; university campus areas.",
        "Offices & Services: Admin offices (office=*), banks, city halls, and courts generating heavy commuter loads.",
        "Retail: Supermarkets, shopping malls, bakeries, and outdoor marketplaces driving daytime commercial flow."
    ])
    
    # Column 2: Nocturnal 🌙
    x2 = x1 + col_w + col_gap
    create_shape(slide4, MSO_SHAPE.ROUNDED_RECTANGLE, x2, Inches(1.6), col_w, Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    col2_title = slide4.shapes.add_textbox(x2 + Inches(0.2), Inches(1.8), col_w - Inches(0.4), Inches(0.5))
    p = col2_title.text_frame.paragraphs[0]
    p.text = "🌙 Nocturnal POIs"
    p.font.name = FONT_HEADER
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = COLOR_ACCENT_BLUE
    
    col2_content = slide4.shapes.add_textbox(x2 + Inches(0.2), Inches(2.4), col_w - Inches(0.4), Inches(4.0))
    col2_content.text_frame.word_wrap = True
    add_bullet_list(col2_content.text_frame, [
        "Active Hours: Populate roads mainly during night/evening intervals (20:00 - 04:00).",
        "Nightlife: Nightclubs (nightclub, peak 23-03), pubs, bars, and live music venues.",
        "Leisure & Entertainment: Cinemas and theaters (peaks at show end 22:00-00:00), casinos, and betting arcs.",
        "Spatial Shift: Shunts traffic weight away from commercial centers towards nightlife districts during weekends."
    ])
    
    # Column 3: H24 / Bimodal 🔄
    x3 = x2 + col_w + col_gap
    create_shape(slide4, MSO_SHAPE.ROUNDED_RECTANGLE, x3, Inches(1.6), col_w, Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    col3_title = slide4.shapes.add_textbox(x3 + Inches(0.2), Inches(1.8), col_w - Inches(0.4), Inches(0.5))
    p = col3_title.text_frame.paragraphs[0]
    p.text = "🔄 H24 & Bimodal POIs"
    p.font.name = FONT_HEADER
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = COLOR_SUCCESS
    
    col3_content = slide4.shapes.add_textbox(x3 + Inches(0.2), Inches(2.4), col_w - Inches(0.4), Inches(4.0))
    col3_content.text_frame.word_wrap = True
    add_bullet_list(col3_content.text_frame, [
        "Emergency Services: Hospitals (hospital), police stations, and fire stations. Continuous activity profile.",
        "Transit Nodes: Airports (aerodrome), railway stations (railway=station), and bus terminals.",
        "Mobility Infrastructure: Multi-level parking lots, EV charging stations, and H24 gas stations (fuel).",
        "Shift Work Industries: Factories (industrial), ports, docks, and nursing homes operating shifts."
    ])
    
    # =========================================================================
    # SLIDE 5: Traffic Distribution Model (Gravity & Dijkstra)
    # =========================================================================
    slide5 = prs.slides.add_slide(blank_layout)
    apply_background(slide5, COLOR_LIGHT_BG)
    add_slide_header(slide5, "Traffic Load Modeling: Network Gravity Model", "TRAFFIC DISTRIBUTION")
    
    # Left Card: Network Distance & Gravity
    create_shape(slide5, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.6), Inches(5.6), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    left_title = slide5.shapes.add_textbox(Inches(1.1), Inches(1.8), Inches(5.0), Inches(0.5))
    p = left_title.text_frame.paragraphs[0]
    p.text = "Network Distance Dijkstra"
    p.font.name = FONT_HEADER
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = COLOR_ACCENT_BLUE
    
    left_content = slide5.shapes.add_textbox(Inches(1.1), Inches(2.4), Inches(5.0), Inches(4.0))
    left_content.text_frame.word_wrap = True
    add_bullet_list(left_content.text_frame, [
        "Network-Based Dijkstra: Calculates shortest path distance d_network(e, p) on the actual street network rather than straight line. Straight-line distance misses one-way constraints and physical barriers.",
        "Gravity Formulation (LaTeX): The load contribution of POIs decays with network distance according to an inverse power law:",
        "  T_raw(e) = \\sum_{p \\in P_s} \\frac{w_s(p)}{\\bigl(1 + d_{\\text{network}}(e, p)\\bigr)^{\\alpha}}",
        "Normalization: Avoids division by zero at d = 0 (yielding maximum load contribution equal to POI weight w).",
        "Decay Rate: Exponent alpha is calibrated to 1.5, representing a natural balance between highly localized impact (alpha=2.0) and excessive flattening (alpha=1.0)."
    ])
    
    # Right Card: Explanation of Parameters
    create_shape(slide5, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.8), Inches(1.6), Inches(5.7), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    right_title = slide5.shapes.add_textbox(Inches(7.1), Inches(1.8), Inches(5.1), Inches(0.5))
    p = right_title.text_frame.paragraphs[0]
    p.text = "Formula Variables & Parameters"
    p.font.name = FONT_HEADER
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = COLOR_ACCENT_BLUE
    
    right_content = slide5.shapes.add_textbox(Inches(7.1), Inches(2.4), Inches(5.1), Inches(4.0))
    right_content.text_frame.word_wrap = True
    add_bullet_list(right_content.text_frame, [
        "T_raw(e): The total accumulated traffic volume before normalization on edge e.",
        "P_s: The complete set of active POIs corresponding to current scenario s.",
        "w_s(p): Generative traffic weight representing active POI p (scaled 0-10).",
        "d_network(e, p): Minimum network distance between edge e and POI p. Calculated as min(delta(u, p), delta(v, p)) where delta represents Dijkstra node distances.",
        "Dijkstra Efficiency: Dijkstra's algorithm is run once per active POI from its snapped node to all network nodes, building a lookup dictionary."
    ])
    
    # =========================================================================
    # SLIDE 6: Cosine Directional Asymmetry
    # =========================================================================
    slide6 = prs.slides.add_slide(blank_layout)
    apply_background(slide6, COLOR_LIGHT_BG)
    add_slide_header(slide6, "Asymmetric Traffic Directionality", "DIRECTIONAL ALIGNMENT")
    
    # Left Card: Mathematical Formulation
    create_shape(slide6, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.6), Inches(5.6), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    left_title = slide6.shapes.add_textbox(Inches(1.1), Inches(1.8), Inches(5.0), Inches(0.5))
    p = left_title.text_frame.paragraphs[0]
    p.text = "Directional Scaling Factor"
    p.font.name = FONT_HEADER
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = COLOR_ACCENT_BLUE
    
    left_content = slide6.shapes.add_textbox(Inches(1.1), Inches(2.4), Inches(5.0), Inches(4.0))
    left_content.text_frame.word_wrap = True
    add_bullet_list(left_content.text_frame, [
        "Directional Realism: Real traffic flows towards POIs in the morning and away in the evening. Basic models treat direction symmetrically; this model integrates cosine alignment.",
        "Flow Modulation Formula (LaTeX): Modulates gravity load based on vector alignment:",
        "  \\beta_{e, p} = 1 + \\gamma \\cdot \\cos\\theta_{e, p}",
        "Cos Theta Definition (LaTeX): Measures alignment between edge vector d_vec and attraction vector a_vec:",
        "  \\cos\\theta_{e, p} = \\frac{\\vec{d}_e \\cdot \\vec{a}_{e, p}}{|\\vec{d}_e| \\cdot |\\vec{a}_{e, p}|}",
        "Intensity Factor: Parameter gamma (calibrated to 0.5) limits asymmetry. Points toward POI (cos theta = 1) scale load by 1.5 (+50%); pointing away (cos theta = -1) scales by 0.5 (-50%)."
    ])
    
    # Right Card: Vector Geometry
    create_shape(slide6, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.8), Inches(1.6), Inches(5.7), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    right_title = slide6.shapes.add_textbox(Inches(7.1), Inches(1.8), Inches(5.1), Inches(0.5))
    p = right_title.text_frame.paragraphs[0]
    p.text = "Vector Geometry & Approximation"
    p.font.name = FONT_HEADER
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = COLOR_ACCENT_BLUE
    
    right_content = slide6.shapes.add_textbox(Inches(7.1), Inches(2.4), Inches(5.1), Inches(4.0))
    right_content.text_frame.word_wrap = True
    add_bullet_list(right_content.text_frame, [
        "Edge Vector (d_vec): Difference vector between end nodes: d_vec = pos(v) - pos(u) representing the road flow heading.",
        "Attraction Vector (a_vec): Vector pointing from edge midpoint to POI coordinate: a_vec = pos(POI) - (pos(u)+pos(v))/2.",
        "Geometric Approximation: Uses Euclidean vectors rather than network topology. Highly reliable since decay factor naturally suppresses distant, topolocigally complex errors.",
        "Impact: Satures inbound lanes during morning peak, leaving outbound lanes completely clear (ideal directionality benchmark)."
    ])
    
    # =========================================================================
    # SLIDE 7: Road Capacity & BPR Congestion
    # =========================================================================
    slide7 = prs.slides.add_slide(blank_layout)
    apply_background(slide7, COLOR_LIGHT_BG)
    add_slide_header(slide7, "Road Capacity & BPR Congestion Model", "SPEED DEGRADATION")
    
    # Left Card: Capacity
    create_shape(slide7, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.6), Inches(5.6), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    left_title = slide7.shapes.add_textbox(Inches(1.1), Inches(1.8), Inches(5.0), Inches(0.5))
    p = left_title.text_frame.paragraphs[0]
    p.text = "Road Capacity Calculation"
    p.font.name = FONT_HEADER
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = COLOR_ACCENT_BLUE
    
    left_content = slide7.shapes.add_textbox(Inches(1.1), Inches(2.4), Inches(5.0), Inches(4.0))
    left_content.text_frame.word_wrap = True
    add_bullet_list(left_content.text_frame, [
        "Lane Scaling: Capacity scales proportionally with the number of lanes. Lanes are parsed from OSM tags, defaulting by highway type if missing.",
        "Capacity Formula (LaTeX): Capacity C(e) of road e is computed as:",
        "  C(e) = \\text{lanes}(e) \\times C_{\\text{lane}}\\bigl(\\text{highway}(e)\\bigr)",
        "Capacity per Lane (C_lane): Road classes dictate flow capability (motorway=2000, primary=1500, secondary=1200, tertiary=900, residential=600, living_street=300 vehicles/hour).",
        "Bottlenecking: High nominal traffic volume on a narrow residential street causes severe travel time hikes compared to a major avenue."
    ])
    
    # Right Card: BPR
    create_shape(slide7, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.8), Inches(1.6), Inches(5.7), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    right_title = slide7.shapes.add_textbox(Inches(7.1), Inches(1.8), Inches(5.1), Inches(0.5))
    p = right_title.text_frame.paragraphs[0]
    p.text = "BPR Congestion Formula"
    p.font.name = FONT_HEADER
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = COLOR_ACCENT_BLUE
    
    right_content = slide7.shapes.add_textbox(Inches(7.1), Inches(2.4), Inches(5.1), Inches(4.0))
    right_content.text_frame.word_wrap = True
    add_bullet_list(right_content.text_frame, [
        "BPR Curve (LaTeX): Standard traffic engineering equation modeling travel time degradation:",
        "  t(e) = t_0(e) \\cdot \\left(1 + 0.15 \\cdot \\left(\\frac{T_{\\text{norm}}(e)}{C_{\\text{norm}}(e)}\\right)^{4}\\right)",
        "t_0(e): Free-flow travel time (length / speed limit).",
        "T_norm / C_norm: Road saturation ratio. Normalized load divided by normalized capacity.",
        "Non-linear Hysteresis: Exponential decay (power of 4) models queue formation: time remains close to t0 below 0.6 saturation, then rises sharply beyond 1.0 (clogged state).",
        "PDDL Integration: Final computed travel times t(e) are set as static speed-limit values inside the problem."
    ])
    
    # =========================================================================
    # SLIDE 8: Scenario 1 - Commuter Rush Hour Setup
    # =========================================================================
    slide8 = prs.slides.add_slide(blank_layout)
    apply_background(slide8, COLOR_LIGHT_BG)
    add_slide_header(slide8, "Scenario 1 Setup: Weekday Morning Peak", "SIMULATION SETUP")
    
    # Left Card: Configuration
    create_shape(slide8, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.6), Inches(5.6), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    left_title = slide8.shapes.add_textbox(Inches(1.1), Inches(1.8), Inches(5.0), Inches(0.5))
    p = left_title.text_frame.paragraphs[0]
    p.text = "Simulation Settings"
    p.font.name = FONT_HEADER
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = COLOR_ACCENT_BLUE
    
    left_content = slide8.shapes.add_textbox(Inches(1.1), Inches(2.4), Inches(5.0), Inches(4.0))
    left_content.text_frame.word_wrap = True
    add_bullet_list(left_content.text_frame, [
        "Timeframe: 07:30 - 09:00 ferial weekday commute.",
        "Source (Start): Piazza Malpighi (west boundary of Bologna historic center). Node ID: st251623733_piazza_malpighi.",
        "Destination (Goal): Rotonda Bernardino Spada (major northeast bypass intersection). Node ID: st2260700859_rotonda_bernardino_spada.",
        "Commuter Traffic Pattern: Centripetal directional flow concentrating vehicles towards school zones, offices, and central logistics corridors."
    ])
    
    # Right Card: Active POIs
    create_shape(slide8, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.8), Inches(1.6), Inches(5.7), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    right_title = slide8.shapes.add_textbox(Inches(7.1), Inches(1.8), Inches(5.1), Inches(0.5))
    p = right_title.text_frame.paragraphs[0]
    p.text = "Active POI Profiles"
    p.font.name = FONT_HEADER
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = COLOR_ACCENT_BLUE
    
    right_content = slide8.shapes.add_textbox(Inches(7.1), Inches(2.4), Inches(5.1), Inches(4.0))
    right_content.text_frame.word_wrap = True
    add_bullet_list(right_content.text_frame, [
        "Active POI Count: 5,706 active POIs snap-mapped onto the Bologna road network.",
        "High Load POIs (w >= 8): Railway stations (w=10), airports (w=10), hospitals (w=9), offices (w=8), and universities (w=8).",
        "Medium Load POIs (w = 7): Primary/secondary schools (school, kindergarten) and supermarkets.",
        "Disabled POIs (w = 0): Nightclubs, pubs, and night-only bars generate zero traffic load during this morning rush hour."
    ])
    
    # =========================================================================
    # SLIDE 9: Scenario 1 - Comparative Path Analysis
    # =========================================================================
    slide9 = prs.slides.add_slide(blank_layout)
    apply_background(slide9, COLOR_LIGHT_BG)
    add_slide_header(slide9, "Routing Results & Performance Metrics", "RESULTS MATRIX")
    
    # Results Table
    rows = 4
    cols = 4
    left = Inches(0.8)
    top = Inches(1.6)
    width = Inches(11.7)
    height = Inches(2.2)
    
    table_shape = slide9.shapes.add_table(rows, cols, left, top, width, height)
    table = table_shape.table
    
    # Column widths
    table.columns[0].width = Inches(3.2)
    table.columns[1].width = Inches(2.8)
    table.columns[2].width = Inches(2.8)
    table.columns[3].width = Inches(2.9)
    
    headers = ["Routing Path", "Travel Time Metric", "Path Distance", "Deviation vs Congested Base"]
    data = [
        ["① Base Path (Free Flow)\nMap 1 (OSM Speed Limits)", "7 min 56 s (476 s)", "4.3 km", "Theoretical baseline"],
        ["② Base Path (Congested)\nMap 2 (S1 Real Conditions)", "16 min 24 s (984 s)", "4.3 km", "+107% travel time penalty"],
        ["③ Recalculated Path (PDDL+)\nMap 3 (Optimal Detour)", "8 min 37 s (517 s)", "4.7 km", "-47% time reduction"]
    ]
    
    # Style Table
    for c in range(cols):
        cell = table.cell(0, c)
        cell.fill.solid()
        cell.fill.fore_color.rgb = COLOR_ACCENT_BLUE
        cell.text_frame.paragraphs[0].text = headers[c]
        cell.text_frame.paragraphs[0].font.bold = True
        cell.text_frame.paragraphs[0].font.name = FONT_HEADER
        cell.text_frame.paragraphs[0].font.size = Pt(13)
        cell.text_frame.paragraphs[0].font.color.rgb = COLOR_TEXT_LIGHT
        cell.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        
    for r in range(len(data)):
        for c in range(cols):
            cell = table.cell(r + 1, c)
            cell.fill.solid()
            if r % 2 == 0:
                cell.fill.fore_color.rgb = COLOR_CARD_BG
            else:
                cell.fill.fore_color.rgb = COLOR_LIGHT_BG
            
            p = cell.text_frame.paragraphs[0]
            p.text = data[r][c]
            p.font.name = FONT_BODY
            p.font.size = Pt(12)
            p.font.color.rgb = COLOR_TEXT_PRIMARY
            p.alignment = PP_ALIGN.LEFT if c == 0 or c == 3 else PP_ALIGN.CENTER
            
            # Specific highlighting
            if c == 1:
                p.font.bold = True
                if r == 1:
                    p.font.color.rgb = COLOR_DANGER
                elif r == 2:
                    p.font.color.rgb = COLOR_SUCCESS
            if c == 3 and r == 2:
                p.font.bold = True
                p.font.color.rgb = COLOR_SUCCESS
                
    # Lower Explanatory Card
    create_shape(slide9, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(4.1), Inches(11.7), Inches(2.7), COLOR_ACCENT_LIGHT, COLOR_ACCENT_BLUE, 1)
    exp_title = slide9.shapes.add_textbox(Inches(1.0), Inches(4.3), Inches(11.3), Inches(0.4))
    p = exp_title.text_frame.paragraphs[0]
    p.text = "Detour Decision & Optimizer Efficiency"
    p.font.name = FONT_HEADER
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = COLOR_ACCENT_BLUE
    
    exp_content = slide9.shapes.add_textbox(Inches(1.0), Inches(4.7), Inches(11.3), Inches(2.0))
    exp_content.text_frame.word_wrap = True
    add_bullet_list(exp_content.text_frame, [
        "Spatial vs. Temporal Optimality: The spatial shortest path (Map 2) forces the vehicle through central arteries (via Agucchi / via Stalingrado) where POI density triggers BPR congestion. Travel time spikes by 107%.",
        "PDDL+ Optimal Bypass (Map 3): The continuous planner actively routes the vehicle around these traffic bottlenecks. It accepts a minor +400m (+9% distance) detour to access low-saturation secondary roads.",
        "Efficacy of Detouring: Travel time drops from 984s back to 517s. This nets a saving of 7 minutes and 46 seconds (-47%), proving the value of dynamic numerical planning over static geometric routing."
    ])
    
    # =========================================================================
    # SLIDE 10: Map 1 & Map 2 Visual Comparison
    # =========================================================================
    slide10 = prs.slides.add_slide(blank_layout)
    apply_background(slide10, COLOR_LIGHT_BG)
    add_slide_header(slide10, "Free Flow vs. Saturated Flow Path", "SPATIAL ANALYSIS")
    
    # Card 1: Map 1 (Free Flow)
    create_shape(slide10, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.6), Inches(5.6), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    map1_title = slide10.shapes.add_textbox(Inches(1.0), Inches(1.8), Inches(5.2), Inches(0.4))
    p = map1_title.text_frame.paragraphs[0]
    p.text = "Map 1: Free Flow Base Route (No Traffic)"
    p.font.name = FONT_HEADER
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = COLOR_TEXT_PRIMARY
    
    if os.path.exists(img1):
        slide10.shapes.add_picture(img1, Inches(1.0), Inches(2.3), Inches(5.2), Inches(4.2))
    else:
        create_shape(slide10, MSO_SHAPE.RECTANGLE, Inches(1.0), Inches(2.3), Inches(5.2), Inches(4.2), COLOR_BORDER)
        txt = slide10.shapes.add_textbox(Inches(1.0), Inches(4.0), Inches(5.2), Inches(0.8))
        txt.text_frame.paragraphs[0].text = "Map 1 Image Missing"
        txt.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        
    # Card 2: Map 2 (Congested Base)
    create_shape(slide10, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.8), Inches(1.6), Inches(5.7), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    map2_title = slide10.shapes.add_textbox(Inches(7.0), Inches(1.8), Inches(5.3), Inches(0.4))
    p = map2_title.text_frame.paragraphs[0]
    p.text = "Map 2: Base Route Under Congestion"
    p.font.name = FONT_HEADER
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = COLOR_DANGER
    
    if os.path.exists(img2):
        slide10.shapes.add_picture(img2, Inches(7.0), Inches(2.3), Inches(5.3), Inches(4.2))
    else:
        create_shape(slide10, MSO_SHAPE.RECTANGLE, Inches(7.0), Inches(2.3), Inches(5.3), Inches(4.2), COLOR_BORDER)
        txt = slide10.shapes.add_textbox(Inches(7.0), Inches(4.0), Inches(5.3), Inches(0.8))
        txt.text_frame.paragraphs[0].text = "Map 2 Image Missing"
        txt.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        
    # =========================================================================
    # SLIDE 11: Map 3 Recalculated Detour Path
    # =========================================================================
    slide11 = prs.slides.add_slide(blank_layout)
    apply_background(slide11, COLOR_LIGHT_BG)
    add_slide_header(slide11, "Recalculated Path Under Traffic Conditions", "DETOUR PATH")
    
    # Left Card: Map 3 Image
    create_shape(slide11, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.6), Inches(6.5), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    map3_title = slide11.shapes.add_textbox(Inches(1.0), Inches(1.8), Inches(6.1), Inches(0.4))
    p = map3_title.text_frame.paragraphs[0]
    p.text = "Map 3: PDDL+ Recalculated Path (Optimal Bypass)"
    p.font.name = FONT_HEADER
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = COLOR_SUCCESS
    
    if os.path.exists(img3):
        slide11.shapes.add_picture(img3, Inches(1.0), Inches(2.3), Inches(6.1), Inches(4.2))
    else:
        create_shape(slide11, MSO_SHAPE.RECTANGLE, Inches(1.0), Inches(2.3), Inches(6.1), Inches(4.2), COLOR_BORDER)
        txt = slide11.shapes.add_textbox(Inches(1.0), Inches(4.0), Inches(6.1), Inches(0.8))
        txt.text_frame.paragraphs[0].text = "Map 3 Image Missing"
        txt.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        
    # Right Card: Path Description
    create_shape(slide11, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(7.6), Inches(1.6), Inches(4.9), Inches(5.2), COLOR_CARD_BG, COLOR_BORDER)
    desc_title = slide11.shapes.add_textbox(Inches(7.8), Inches(1.8), Inches(4.5), Inches(0.4))
    p = desc_title.text_frame.paragraphs[0]
    p.text = "Path Detour Observations"
    p.font.name = FONT_HEADER
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = COLOR_ACCENT_BLUE
    
    desc_content = slide11.shapes.add_textbox(Inches(7.8), Inches(2.3), Inches(4.5), Inches(4.2))
    desc_content.text_frame.word_wrap = True
    add_bullet_list(desc_content.text_frame, [
        "Saturated Corridor Avoidance: Visualizing Map 2, the base path is clogged due to schools/offices on primary roads. Map 3 diverts immediately.",
        "Agucchi Bottleneck Bypass: The PDDL+ plan steers away from Agucchi corridor, shifting onto secondary bypasses.",
        "Minimal Distance Tradeoff: By adding just 400m of distance (+9%), the planner achieves a massive -47% travel time reduction (517s vs 984s).",
        "Significance: Proves PDDL+ continuous time and numeric capabilities excel at solving dynamic, state-dependent transportation problems."
    ])

    prs.save("/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/presentation.pptx")
    print("PowerPoint presentation generated successfully!")

if __name__ == "__main__":
    main()
