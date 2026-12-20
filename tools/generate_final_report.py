# -*- coding: utf-8 -*-
"""CDTP Final Report (FR-1557) v2: boxed sections like the sample report, signed cover,
robot facts from the robot_esp32 repository, photos from the team's videos.
usage: python gen2.py <unzipped plan dir> <assets dir> <out.docx>"""
import re, shutil, zipfile, os, sys
from xml.sax.saxutils import escape
from PIL import Image

SRC, ASSETS, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
TMP = OUT + '.dir'
if os.path.exists(TMP):
    shutil.rmtree(TMP)
shutil.copytree(SRC, TMP)

doc = open(os.path.join(TMP, 'word/document.xml'), encoding='utf8').read()
rels_path = os.path.join(TMP, 'word/_rels/document.xml.rels')
rels = open(rels_path, encoding='utf8').read()

# ---------------- media ----------------
RID = [100]
def add_media(fname):
    RID[0] += 1
    rid = f'rId{RID[0]}'
    ext = os.path.splitext(fname)[1].lower()
    target = f'media/x{RID[0]}{ext}'
    shutil.copy(os.path.join(ASSETS, fname), os.path.join(TMP, 'word', target))
    global rels
    rels = rels.replace('</Relationships>',
        f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="{target}"/></Relationships>')
    w, h = Image.open(os.path.join(ASSETS, fname)).size
    return rid, w, h

DOCPR = [200]
def drawing(rid, cx, cy, name='Picture'):
    DOCPR[0] += 1
    return (f'<w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:effectExtent t="0" r="0" b="0" l="0"/><wp:docPr id="{DOCPR[0]}" name="{name} {DOCPR[0]}"/>'
            '<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:nvPicPr><pic:cNvPr id="0" name="" descr=""/>'
            '<pic:cNvPicPr><a:picLocks noChangeAspect="1" noChangeArrowheads="1"/></pic:cNvPicPr></pic:nvPicPr><pic:blipFill>'
            f'<a:blip r:embed="{rid}" cstate="none"/><a:srcRect/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr bwMode="auto"><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing>')

EMU_IN = 914400

# ---------------- cover ----------------
head_end = doc.index('<w:body>') + len('<w:body>')
cover_end = doc.rfind('<w:p>', 0, doc.index('Abstract'))
head, cover = doc[:head_end], doc[head_end:cover_end]
sect = doc[doc.index('<w:sectPr>'):doc.index('</w:body>')]

cover = cover.replace('MULTIDISCIPLINARY DESIGN PROJECT MANAGEMENT PLAN',
                      'MULTIDISCIPLINARY DESIGN PROJECT</w:t></w:r></w:p>'
                      '<w:p><w:pPr><w:spacing w:before="240" w:after="120"/><w:jc w:val="center"/></w:pPr>'
                      '<w:r><w:rPr><w:rFonts w:ascii="Arial" w:cs="Arial" w:eastAsia="Arial" w:hAnsi="Arial"/><w:b/><w:bCs/>'
                      '<w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr><w:t xml:space="preserve">FINAL REPORT')
cover = cover.replace('FACULTY OF ELECTRICAL AND ELECTRONICS', 'FACULTY OF ELECTRICAL AND ELECTRONICS ENGINEERING')
cover = cover.replace('Note: The form must be completed using Arial font, size 10, and should not exceed 10 pages in total.', '')
cover = cover.replace('Project Management Plan Delivery Date: ', 'Project Final Report Submission Date: ')
cover = re.sub(r'(<w:t[^>]*>)[^<]*/ 11 / 2026', r'\1...... / 01 / 2027', cover)

# signatures cut from the signed management plan, same member order
members = ['Aziz Recep', 'Yusuf Ba', 'Aydo', 'Dilara', 'Ahmed Ali']
rows = cover.split('<w:tr>')
for i, r in enumerate(rows):
    for k, m in enumerate(members):
        if m in r:
            rid, w, h = add_media(f'sig{k + 1}.png')
            cy = int(0.36 * EMU_IN); cx = int(cy * w / h)
            empty = '<w:t xml:space="preserve"></w:t>'
            j = r.rfind(empty)
            assert j > 0, m
            r = r[:j] + '</w:r><w:r>' + drawing(rid, cx, cy, 'Signature') + r[j + len(empty):]
            rows[i] = r
cover = '<w:tr>'.join(rows)
assert cover.count('Signature ') >= 5 and 'FINAL REPORT' in cover

# ---------------- builders ----------------
RF = '<w:rFonts w:ascii="Arial" w:cs="Arial" w:eastAsia="Arial" w:hAnsi="Arial"/>'

def runs(text, size=20, bold=False, italic=False):
    out = []
    for part in re.split(r'(\*\*.+?\*\*|\{\{.+?\}\})', text):
        if not part:
            continue
        b, hl, t = bold, False, part
        if part.startswith('**'):
            b, t = True, part[2:-2]
        elif part.startswith('{{'):
            hl, t = True, '[' + part[2:-2] + ']'
        rpr = RF + ('<w:b/><w:bCs/>' if b else '') + ('<w:i/><w:iCs/>' if italic else '') + \
              ('<w:highlight w:val="yellow"/>' if hl else '') + f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
        out.append(f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{escape(t)}</w:t></w:r>')
    return ''.join(out)

def para(text, jc='both', after=100, before=0, size=20, bold=False, italic=False, ind=0, keep=False, line=252):
    ppr = (f'<w:ind w:left="{ind}"/>' if ind else '') + f'<w:spacing w:after="{after}" w:before="{before}" w:line="{line}"/>'
    if keep:
        ppr = '<w:keepNext/>' + ppr
    return f'<w:p><w:pPr>{ppr}<w:jc w:val="{jc}"/></w:pPr>{runs(text, size, bold, italic)}</w:p>'

BORDER = ('<w:top w:val="single" w:color="000000" w:sz="6"/><w:left w:val="single" w:color="000000" w:sz="6"/>'
          '<w:bottom w:val="single" w:color="000000" w:sz="6"/><w:right w:val="single" w:color="000000" w:sz="6"/>')

def cell(content_xml, w, shade=None, mar=70):
    sh = f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>' if shade else ''
    return (f'<w:tc><w:tcPr><w:tcW w:type="dxa" w:w="{w}"/><w:tcBorders>{BORDER}</w:tcBorders>{sh}'
            f'<w:tcMar><w:top w:type="dxa" w:w="40"/><w:left w:type="dxa" w:w="{mar}"/><w:bottom w:type="dxa" w:w="40"/>'
            f'<w:right w:type="dxa" w:w="{mar}"/></w:tcMar><w:vAlign w:val="center"/></w:tcPr>{content_xml}</w:tc>')

def cpara(t, size=17, bold=False, jc='left'):
    return (f'<w:p><w:pPr><w:spacing w:after="0" w:before="0" w:line="228"/><w:jc w:val="{jc}"/></w:pPr>'
            + runs(t, size, bold) + '</w:p>')

# ---- box machinery: every subsection's body sits in a one-cell bordered table
BODY, BOX = [], []
BOXW = 9638
def flush():
    if not BOX:
        return
    inner = ''.join(BOX)
    if inner.rstrip().endswith('</w:tbl>'):
        inner += para('', after=0)
    BODY.append(f'<w:tbl><w:tblPr><w:tblW w:type="dxa" w:w="{BOXW}"/><w:tblLayout w:type="fixed"/></w:tblPr>'
                f'<w:tblGrid><w:gridCol w:w="{BOXW}"/></w:tblGrid><w:tr>'
                + cell(inner, BOXW, mar=140).replace('<w:vAlign w:val="center"/>', '')
                + '</w:tr></w:tbl>' + para('', after=80))
    BOX.clear()

def a(x):           # add to current box
    BOX.append(x)

def outside(x):     # add outside any box
    flush(); BODY.append(x)

def H1(t):
    outside(para(t, 'left', 120, 200, 22, True, keep=True))

def H2(t):          # starts a new box, title inside like the sample
    flush(); a(para(t, 'left', 80, 60, 20, True, keep=True))

def H3(t):
    a(para(t, 'left', 60, 120, 20, True, keep=True))

def P(t):
    a(para(t, 'both', 100, 0, 20))

def bullet(t):
    a('<w:p><w:pPr><w:pStyle w:val="ListParagraph"/><w:numPr><w:ilvl w:val="0"/><w:numId w:val="2"/></w:numPr>'
      '<w:spacing w:after="40" w:before="0" w:line="252"/><w:jc w:val="both"/></w:pPr>' + runs(t) + '</w:p>')

def table(headers, rows_, widths, size=16, center_cols=()):
    scale = (BOXW - 400) / sum(widths)
    widths = [int(w * scale) for w in widths]
    grid = ''.join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    x = (f'<w:tbl><w:tblPr><w:tblW w:type="dxa" w:w="{sum(widths)}"/><w:jc w:val="center"/>'
         f'<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>')
    x += '<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>' + ''.join(
        cell(cpara(h, size, True, 'center'), w, 'D9E2F3') for h, w in zip(headers, widths)) + '</w:tr>'
    for r in rows_:
        x += '<w:tr><w:trPr><w:cantSplit/></w:trPr>' + ''.join(
            cell(''.join(cpara(line, size, False, 'center' if i in center_cols else 'left') for line in str(c).split('\n')), w)
            for i, (c, w) in enumerate(zip(r, widths))) + '</w:tr>'
    a(x + '</w:tbl>' + para('', after=60))

def caption_table(t):
    a(para(t, 'center', 60, 60, 18, keep=True))

FIG = [0]
def figure(fname, width_in, caption):
    FIG[0] += 1
    rid, w, h = add_media(fname)
    cx = int(width_in * EMU_IN); cy = int(cx * h / w)
    a(f'<w:p><w:pPr><w:keepNext/><w:spacing w:after="60" w:before="100"/><w:jc w:val="center"/></w:pPr><w:r>{drawing(rid, cx, cy, "Figure")}</w:r></w:p>')
    a(para(f'Figure {FIG[0]}. {caption}', 'center', 140, 0, 18))
    return FIG[0]

def figure_placeholder(caption, what):
    FIG[0] += 1
    w = 6400
    dash = ''.join(f'<w:{s} w:val="dashed" w:color="808080" w:sz="8"/>' for s in ('top', 'left', 'bottom', 'right'))
    inner = cpara('{{PHOTO ' + str(FIG[0]) + ' – to be inserted}}', 18, True, 'center') + cpara(what, 17, False, 'center')
    a(f'<w:tbl><w:tblPr><w:tblW w:type="dxa" w:w="{w}"/><w:jc w:val="center"/><w:tblLayout w:type="fixed"/></w:tblPr>'
      f'<w:tblGrid><w:gridCol w:w="{w}"/></w:tblGrid><w:tr><w:trPr><w:cantSplit/><w:trHeight w:val="2200" w:hRule="atLeast"/></w:trPr>'
      f'<w:tc><w:tcPr><w:tcW w:type="dxa" w:w="{w}"/><w:tcBorders>{dash}</w:tcBorders><w:vAlign w:val="center"/></w:tcPr>{inner}</w:tc></w:tr></w:tbl>')
    a(para(f'Figure {FIG[0]}. {caption}', 'center', 140, 60, 18))
    return FIG[0]

def boxed_titled(title, texts):
    flush()
    x = (f'<w:tbl><w:tblPr><w:tblW w:type="dxa" w:w="{BOXW}"/><w:tblLayout w:type="fixed"/></w:tblPr>'
         f'<w:tblGrid><w:gridCol w:w="{BOXW}"/></w:tblGrid>')
    if title:
        x += '<w:tr>' + cell(cpara(title, 20, True, 'center'), BOXW) + '</w:tr>'
    x += '<w:tr>' + cell(''.join(para(t, 'both', 100, 0, 20) for t in texts), BOXW, mar=140) + '</w:tr></w:tbl>'
    BODY.append(x + para('', after=80))

# =====================================================================
# CONTENT
# =====================================================================
outside(para('PREFACE', 'left', 120, 0, 20, True))
boxed_titled(None, [
    'This report was prepared by undergraduate students as part of the Multidisciplinary Design Project course '
    'conducted within the Faculty of Electrical and Electronics Engineering of Yıldız Technical University during the '
    '2026–2027 Fall semester. The project topic was a two-wheeled, actively self-balancing support robot that carries '
    'a closed medicine box inside a home, is steered by a wearable glove, returns to a charging station and is '
    'evaluated objectively by a smartphone application. The team brought together students of Computer Engineering, '
    'Control and Automation Engineering, Electronics and Communication Engineering and Biomedical Engineering. Each '
    'member contributed within their own discipline and also took over tasks outside it, because the team had no '
    'Electrical Engineering member. Working on one integrated product with shared interfaces and regular integration '
    'sessions gave every member real experience of multidisciplinary engineering practice.',
    'We thank our advisor Prof. Dr. Gökhan Bilgin for his guidance throughout the semester, and the laboratory staff of '
    'the Faculty for their help with the workshop and measurement equipment.'])

outside(para('ABSTRACT', 'left', 120, 120, 20, True))
boxed_titled('Project Summary', [
    'Elderly and mobility-impaired people living at home often need small routine help, such as having their medicine '
    'brought to them (WHO, 2015; United Nations, 2019). This project designed, built and tested a low-cost, two-wheeled, '
    'actively self-balancing support robot that carries a closed medicine box, is steered by a wearable glove, returns '
    'to a charging station and is monitored by a smartphone application that produces an automatic, tamper-evident '
    'PASS/FAIL record for every test.',
    'The robot is built around an ESP32-WROOM-32D, a GY-91 inertial measurement unit, two JGB37-520 encoder gear motors '
    'driven by BTS7960 drivers and a 3S Li-ion pack. A 200 Hz control loop estimates pitch with an adaptive '
    'complementary filter, distance and speed from wheel encoders and yaw from gyroscope–encoder fusion, and runs a '
    'cascade of position, speed, pitch and yaw-rate controllers whose gains were derived from a MATLAB/Simulink model '
    '(Grasser et al., 2002; Åström & Murray, 2008). The robot serves an HTTP command API and a WebSocket telemetry '
    'stream over Wi-Fi: the glove sends the five commands (forward, backward, left, right, stop) to this API, and the '
    'Android application subscribes to the telemetry at about 10 Hz. The application tracks ArUco markers on the robot, '
    'the box and the floor (Garrido-Jurado et al., 2014), measures distance and direction through a floor homography, '
    'evaluates each rubric task with rule-based evaluators and stores every result in a SHA-256 hash chain '
    '(Haber & Stornetta, 1991).',
    'In tests the robot balanced on a tiled floor, recovered from hand pushes and kept its balance with a load on the '
    'top deck. The application received the robot API telemetry at 10 frames per second and its 23 unit tests passed. '
    'Final evaluation scores are given in Section 3. Realistic constraints were considered: total cost was {{XXXX}} TL, '
    'within the planned 6,150–13,400 TL; the supply stays below 24 V DC with a BMS-protected pack and an emergency '
    'stop; and no personal health data is collected.'])
boxed_titled(None, ['**Keywords:** Self-balancing robot, inverted pendulum, ESP32, complementary filter, cascade control, '
                    'wearable glove, Wi-Fi HTTP/WebSocket API, Android, ArUco, tamper-evident logging, assistive home care.'])

# ---- 1
H1('1. INTRODUCTION')
H2('1.1. Problem Definition')
P('The share of older people in the population is rising steadily (United Nations, 2019). Many of them live alone or '
  'with limited mobility and depend on caregivers for simple daily tasks such as taking their medicine on time '
  '(WHO, 2015). Carrying a medicine package across a room looks trivial, but for a person who has difficulty walking it '
  'means a risk of falling, and for a caregiver it means repeated small interruptions. Commercial service robots that '
  'could help are expensive, closed and hard to repair, and their performance is rarely measured objectively.')
P('A two-wheeled self-balancing robot has a small footprint, turns on the spot and moves easily between furniture '
  '(Grasser et al., 2002). It is, however, inherently unstable, so carrying a load on it, steering it intuitively and '
  'docking it to a charger are real engineering problems that need several disciplines at once: control, electronics, '
  'biomedical signal processing and software.')
H2('1.2. Project Aim')
P('The aim was to build a low-cost, safe and reliable two-wheeled support robot that (i) keeps its balance actively '
  'while carrying a closed medicine box, (ii) is guided by a caregiver wearing a sensor glove, (iii) returns to its '
  'charging station, and (iv) has its whole performance measured and reported by a smartphone application in a way '
  'that cannot be changed afterwards. Following the course principle “results are graded, not methods”, every '
  'objective was tied to a pass/fail test of the official 5 × 20 evaluation rubric.')
H2('1.3. Project Scope')
P('The scope covered five modules: (A) balance and motion, (B) wearable glove, (C) charging station, (D) mobile '
  'monitoring and evaluation application, and (E) medicine-box transport. The mandatory rules of the specification were '
  'part of the scope: two wheels only; active balance (the robot must not stand up by itself with its motors '
  'unpowered); supply at most 24 V DC; a BMS-protected lithium pack, a motor-line fuse and an accessible emergency stop; '
  'no ready-made balancing kit; no manual plugging or placing on the station; and a charge LED driven by hardware. The '
  'robot never selects, doses or administers medicine; it only carries a closed box prepared by a caregiver.')
H2('1.4. Methods and Approach Used')
P('A hardware–software co-design approach was followed. The robot was modelled as a wheeled inverted pendulum (Kim et '
  'al., 2005) and the controller gains were computed from a MATLAB/Simulink model before being tuned on the real robot. '
  'Pitch is estimated with an adaptive complementary filter (Mahony et al., 2008) and controlled by a cascade of '
  'position, speed, pitch and yaw-rate loops (Åström & Murray, 2008). All units communicate over Wi-Fi: the robot '
  'exposes a versioned HTTP command API and a WebSocket telemetry stream, which made it possible to develop the glove '
  'and the phone application independently, against a mock server that implements the same contract. The mobile '
  'application uses fiducial markers and a planar homography (Hartley & Zisserman, 2004) to measure motion, and '
  'rule-based evaluators that apply the rubric thresholds. The project was managed in six phases and twelve work '
  'packages, each with a named owner and an acceptance test taken from the rubric.')
H2('1.5. Overall Assessment of Results')
P('By the end of the semester the balancing robot, its firmware and network API, and the mobile evaluation application '
  'were completed and integrated. The robot balanced on a hard floor, recovered from pushes and carried a load on its top '
  'deck (Figure 7). The application connected to the robot API and displayed and recorded its telemetry, and evaluated '
  'the tests automatically. In the final evaluation the team scored {{XX}}/100: {{X}}/20 in balance and motion, '
  '{{X}}/20 in glove control, {{X}}/20 in autonomous charging, {{X}}/20 in the mobile application and {{X}}/20 in the '
  'integrated task. Detailed results are given in Section 3.')
H2('1.6. Social, Ethical and Sustainability Dimensions of Design')
P('**Health and safety:** the robot runs from a 3S Li-ion pack (12.6 V maximum) with a BMS, far below the 24 V DC '
  'limit. The firmware arms the motors only when the IMU is valid, calibration is complete, no fault is latched and the '
  'tilt is below 15°; it cuts the motors beyond 70°, and “stop” and “disarm” are accepted from any client even without '
  'a session. Network motion commands expire after 2.5 s without a heartbeat. **Ethics and privacy:** the robot does '
  'not decide anything about medication. The application records only robot telemetry and video of the test area; no '
  'personal or health data is collected. **Economic and manufacturability:** all parts are common modules from local '
  'suppliers; the total cost was {{XXXX}} TL. Standard connectors and modular boards allow repair with basic tools, and '
  'the firmware documents every pin, sign convention and physical parameter so the design can be rebuilt. '
  '**Environment and sustainability:** a rechargeable battery, reusable development boards and acrylic/3D-printed parts '
  'that can be re-cut or recycled keep waste low. **Social:** the project demonstrates an affordable assistive device '
  'that can reduce the daily load on caregivers and increase the independence of elderly people at home.')

# ---- 2
H1('2. MATERIALS, METHODS, AND MANAGEMENT STRUCTURE')
H2('2.1. System General Architecture')
P('The system consists of the robot, the wearable glove, the charging station and an Android phone (Figure 1). All '
  'units share one Wi-Fi network: either the robot’s own access point (192.168.4.1) or a station-mode network, where '
  'the robot is also reachable as robot.local. The robot’s ESP32 runs the 200 Hz estimation and control loop on one '
  'core and the network services on the other. Commands from the glove reach the robot as HTTP requests and are queued '
  'to the same command handler as the serial console, so the network never writes to the motors directly. The phone '
  'opens a session and subscribes to the WebSocket telemetry, which carries the robot state about ten times per second. '
  'The phone also tracks ArUco markers on the robot (ID 0), on the box (ID 1), on the four floor corners (IDs 10–13) '
  'and on the station (ID 20).')
figure('arch_v2.png', 6.2, 'System architecture and interfaces')

H2('2.2. Hardware Components')
H3('2.2.1. Chassis, Drive and Power')
P('The robot has two acrylic decks joined by metal spacers. The drive train and the motor drivers are on the lower '
  'deck; the 3S Li-ion pack with its BMS, the buck regulator, the ESP32 and the IMU are on the upper deck (Figure 2). '
  'Two 12 V, 333 rpm JGB37-520 gear motors with quadrature encoders drive 65 mm wheels; each motor has its own BTS7960 '
  'driver, switched at 20 kHz with 10-bit resolution, and the four enable inputs share one GPIO with an external '
  '10 kΩ pull-down so the drivers stay off while the ESP32 boots. Table 1 lists the components and the physical '
  'parameters used by the firmware.')
caption_table('Table 1. Robot components and parameters (from RobotConfig.h)')
table(['Item', 'Value / component', 'Note'], [
    ['Controller', 'ESP32-WROOM-32D', 'Control on one core, Wi-Fi/HTTP/WS on the other'],
    ['IMU', 'GY-91 (accelerometer + gyroscope over I²C)', 'Address 0x68/0x69; magnetometer not used'],
    ['Motors', '2 × JGB37-520, 12 V, 333 rpm, encoder', '1320 counts per wheel turn (11 × 30 × 4)'],
    ['Motor drivers', '2 × BTS7960', 'PWM 20 kHz, 10 bit; common enable on GPIO 23'],
    ['Wheels / track', '65 mm (r = 0.0325 m) / 0.26 m', 'Used for odometry and encoder yaw'],
    ['IMU height', '0.044 m above the axle', 'Used for rotational acceleration compensation'],
    ['Power', '3S Li-ion pack + BMS, buck regulator, e-stop', 'Regulated supply for the ESP32'],
    ['Control period', '5 ms (200 Hz)', 'Network telemetry every 100 ms'],
], [1700, 3700, 4000])
figure('fig_bench.jpg', 5.2, '(a) First balance trial on the bench, ESP32 tethered by USB; (b) upper deck with the '
       '3S Li-ion pack, BMS and buck regulator')

H3('2.2.2. State Estimation and Balance Control (Module A)')
P('**Estimation.** Pitch is propagated with the gyroscope and corrected with the accelerometer angle. Before the '
  'correction, the rotational acceleration caused by the IMU height and the forward acceleration estimated from the '
  'encoders are removed. The accelerometer weight is reduced when the forward acceleration, the deviation of the '
  'acceleration norm from g or the accelerometer–gyroscope mismatch grows, and it is set to zero outside 7–13 m/s²; '
  'the nominal time constant is 1.5 s. When both wheels, the gyroscope and the accelerometer have been calm for 0.4 s, '
  'a stronger 0.5 s correction is used. Distance is computed from the two encoders with a pitch compensation term, '
  'speed from a four-sample difference with an 8 Hz filter, and yaw from the gyroscope corrected by the differential '
  'encoder yaw with a 0.5 s time constant. The pitch rate used in the controller is filtered at 15 Hz.')
P('**Control.** The controller is a cascade (Figure 3). In Hold and Glove modes a position P loop turns the distance '
  'error into a speed target; a speed PI loop turns the ramped speed target into a pitch reference, limited to ±10°; '
  'and a pitch PV loop (proportional on pitch error, derivative on the measured pitch rate) produces the common motor '
  'duty. A separate yaw P loop with a braking profile and a yaw-rate PI loop produce the turning duty, which uses only '
  'the duty left over by the balance loop. Anti-windup terms keep the speed integral consistent when the pitch '
  'reference or the motor duty saturates. The default gains, computed with the MATLAB/Simulink model, are listed in '
  'Table 2; they can be changed at run time in RAM and are returned to these values on reset.')
figure('control_v2.png', 6.2, 'Cascade control structure of the robot (200 Hz)')
caption_table('Table 2. Controller gains used on the robot')
table(['Gain', 'Value', 'Gain', 'Value'], [
    ['pitchKp', '3.854', 'yawKp', '1.5'],
    ['pitchKd', '0.402', 'yawRateKp', '0.327'],
    ['speedKp', '0.548', 'yawRateKi', '3.270'],
    ['speedKi', '0.290', 'yawRateKaw', '10'],
    ['positionKp', '0.4', 'kaw / ktrack', '4 / 4'],
    ['beta', '0.25', '', ''],
], [2200, 1600, 2200, 1600], center_cols=(1, 3))
P('**Modes and safety.** The firmware has four modes: Balance (hold upright at zero speed), Hold (hold position and '
  'heading), Glove (each command moves the robot 0.5 m or turns it 90°) and Drive (continuous speed and turn-rate '
  'commands that must be refreshed every 600 ms). In Drive mode a balance-priority guard sets the motion targets to zero '
  'when the pitch reaches 12°, the predicted pitch reaches 15° or the duty stays above 0.40 for 60 ms, and releases '
  'them only after 0.35 s of stable recovery. Target speeds are limited to 0.4 m/s and 0.6 rad/s in Hold and Balance. '
  'A calibration routine averages 800 samples while the robot is held level to find the gyroscope bias and the pitch '
  'zero.')

H3('2.2.3. Wearable Glove (Module B)')
P('The glove carries an ESP32 and an IMU on the back of the hand. Hand tilt is mapped to the five commands: forward and '
  'backward tilt give FORWARD and BACKWARD, sideways tilt gives LEFT and RIGHT, and a flat hand gives STOP. A command '
  'must stay above its threshold for {{XXX}} ms, and hysteresis prevents flicker between commands. The glove joins the '
  'same Wi-Fi network as the robot and sends each recognised command as an HTTP POST to /api/command, using its own '
  'session and increasing command numbers, after switching the robot to Glove mode. Because only one network client may '
  'control the robot at a time and control expires 2.5 s after the last heartbeat, a glove that loses its connection '
  'cannot leave the robot moving. {{Glove firmware details and calibration values – from Dilara’s final code.}}')
figure_placeholder('Wearable control glove', 'The glove worn on a hand, with the ESP32, IMU and battery visible.')

H3('2.2.4. Charging Station (Module C)')
P('The station has a funnel-shaped cradle that guides the robot mechanically, spring contacts for charging and a '
  '38 kHz infrared beacon for the approach. The charger’s hardware CHG/STAT output drives the charge LED directly. The '
  'robot firmware reserves GPIO 27 and 14 for the left and right IR receivers, GPIO 13 for the dock contact and GPIO 34 '
  'for the battery voltage divider. {{Describe the final state of the station and of autonomous docking.}}')
figure_placeholder('Charging station with the robot docked and the hardware charge LED on',
                   'Side view of the docked robot; the CHG/STAT LED should be clearly lit.')

H3('2.2.5. Medicine-Box Carrier (Module E)')
P('The closed medicine box is carried on the upper deck, low and centred above the axle so that it shifts the centre '
  'of mass as little as possible. It is held by {{side walls / strap}} so that it stays on the robot during the whole '
  'task without being screwed or glued to the body. Because the controller computes the pitch reference from the speed '
  'loop instead of assuming zero, the robot finds its own balance angle when the load moves the centre of mass. An '
  'ArUco marker on the box (ID 1) lets the application detect a dropped box.')

H2('2.3. Software Architecture and Communication')
H3('2.3.1. Robot HTTP API and WebSocket Telemetry')
P('The robot serves its web interface and a versioned API (v1) on port 80; Table 3 lists the endpoints. A client first '
  'requests a session token, then opens the WebSocket and sends one subscribe message; from then on the robot pushes '
  'its full state about every 100 ms. Commands are numbered: each new command gets a higher number, a lost reply is '
  'retried with the same number and text (the robot does not apply it twice), and the result is read back as queued, '
  'applied, rejected or cancelled. Reading telemetry never takes control, so the phone can watch the robot while the '
  'glove drives it. The same contract is implemented by a mock server, which the glove and the phone application used '
  'for development before the robot was ready; switching to the robot only changes the base address.')
caption_table('Table 3. Robot API (v1) endpoints')
table(['Method', 'Path', 'Purpose'], [
    ['POST', '/api/session', 'New session token (16 hex characters); does not take control'],
    ['GET / WS', '/ws', 'Telemetry stream after {"type":"subscribe","client":…}, ~10 Hz'],
    ['GET', '/api/state', 'Single state snapshot (no session needed)'],
    ['POST', '/api/command', 'Numbered command: arm, mode …, forward, backward, left, right, stop, drive V W …'],
    ['GET', '/api/command?client=&id=', 'Result of the latest command'],
    ['POST', '/api/heartbeat', 'Renew (every ~500 ms) or release network control'],
], [1300, 2700, 5400], center_cols=(0,))
P('The telemetry fields used by the application are pitch and pitch reference (degrees), distance (m), speed (m/s), '
  'yaw (degrees) and yaw rate (rad/s), the mode, the armed, busy and calibrated flags, the fault string and the Wi-Fi '
  'signal strength. The current firmware does not yet publish battery level or charging state; the application reads '
  'them automatically if the fields battery and charging are added, and otherwise shows them as “not published”.')

H3('2.3.2. Mobile Monitoring and Evaluation Application (Module D)')
P('The Android application was written in Kotlin with Jetpack Compose, CameraX, OpenCV (Bradski, 2000), OkHttp and '
  'the Room database. It has seven screens: connection, calibration, task selection, live test, result, records and '
  'settings.')
bullet('**Connection and telemetry:** the “Robot Wi-Fi API” link opens a session, subscribes to /ws and converts each '
       'state message into the application’s telemetry model; tilt is taken from pitch. The robot’s mode, armed state, '
       'fault, speed, distance and yaw are shown live (Figure 6). If the WebSocket is silent for 1 s, the application '
       'polls /api/state every 500 ms, as the API documentation recommends, while the socket reconnects in the '
       'background. Packet age, mean period, largest gap and disconnections are computed; if no data arrives for more '
       'than 2 s the screen shows LINK LOST and logs the event. The application only watches the robot: it never '
       'sends commands or takes control. BLE, classic Bluetooth, UDP and a built-in simulator remain available as '
       'alternative links.')
bullet('**Calibration:** when the four floor markers (IDs 10–13) are visible, a homography from pixels to metres is '
       'computed from the average of 15 frames; the station position is stored as well, and a “camera moved” warning '
       'appears if the markers shift by more than 25 px.')
bullet('**Motion and direction:** position and heading come from marker 0, smoothed over 7 frames. Over a 0.5 s window '
       'the robot is labelled STATIC (|v| < 0.03 m/s, |ω| < 10°/s), MOVING, TURNING (|ω| ≥ 20°/s) or RECOVERING '
       '(|tilt| ≥ 5° and decreasing), with direction FORWARD/BACKWARD/LEFT/RIGHT.')
bullet('**Automatic evaluation:** five rule-based evaluators (static balance, guidance, charging, recovery and '
       'integrated task) apply the rubric thresholds: 30 ± 2 s balance with < 0.10 m drift; guidance distance 0.8–1.2 m '
       'or 0.3–0.7 m for the 0.5 m glove commands, in the expected direction and ending STATIC; turns of 60–120°; '
       'charging within 5 s of docking and off within 2 s of removal; recovery from ±10° within 10 s. A box is marked '
       'DROPPED if marker 1 is more than 0.15 m from marker 0 or missing for more than 1 s.')
bullet('**Tamper-evident record:** each test record holds timestamps, measured values, decision, telemetry samples, '
       'event log, trajectory, the thresholds and the SHA-256 of the video (NIST, 2015). Its hash is SHA-256(previous '
       'hash + canonical JSON of the record), forming a chain (Haber & Stornetta, 1991). The database layer has only '
       'insert and select operations, a started test cannot be cancelled, “Verify chain” recomputes every hash, and a '
       'PDF report can be shared for each test. The thresholds were frozen in week 12 with a one-way FREEZE switch.')
figure('fig_app.jpg', 6.2, 'Mobile application connected to the robot API (test phone, mock server): robot mode, '
       'pitch, speed, encoder distance, yaw and the fields not yet published by the firmware')

H2('2.4. Energy Consumption')
P('The motors dominate the energy use; the ESP32, IMU and Wi-Fi link draw only a small fraction. The robot balanced '
  'continuously for about {{XX}} minutes on one charge, far more than the few minutes needed for one integrated '
  'mission. Telemetry is sent only to subscribed clients, and slow clients are dropped instead of being buffered, '
  'which keeps the network load on the ESP32 low.')

H2('2.5. Project Management')
H3('2.5.1. Work Plan and Milestones')
P('The project followed the work-time table of the management plan: twelve work packages over 14 weeks, with regular '
  'integration meetings in the laboratory and advisor meetings every two weeks. Two changes were made during the '
  'semester: the glove → robot and robot → phone links were moved from ESP-NOW and BLE to a single Wi-Fi HTTP/WebSocket '
  'API, which simplified integration; and a mock server implementing the API was introduced so that the glove and the '
  'application could be tested before the robot was ready. Table 4 compares the planned milestones with what was '
  'achieved.')
caption_table('Table 4. Planned and achieved milestones')
table(['No', 'Week', 'Milestone', 'Status'], [
    ['M1', '4', 'Architecture, state machine and interfaces approved; parts ordered', '{{Done, week X}}'],
    ['M2', '7', 'First active balance; glove sends five commands; app shows live telemetry and tracking', 'Balance: 10.12.2026 videos; {{glove}}'],
    ['M3', '10', 'Commanded motion with the box; station charges with hardware LED; app distance error < ±5 cm', '{{Done, week X}}'],
    ['M4', '12', 'Integrated mission end-to-end; firmware, parameters and thresholds frozen', '{{Done, week X}}'],
    ['M5', '14 / Final', 'Rubric rehearsal and integrated runs recorded; final report and demonstration', '{{Done}}'],
], [700, 1000, 5600, 2300], center_cols=(0, 1))
H3('2.5.2. Budget')
caption_table('Table 5. Planned and actual cost')
table(['Item group', 'Planned (TL)', 'Actual (TL)'], [
    ['Robot MCU (ESP32) and IMU', '450 – 1,050', '{{ }}'],
    ['Geared encoder motors and motor drivers', '950 – 2,050', '{{ }}'],
    ['Wheels, hubs, couplings', '350 – 700', '{{ }}'],
    ['Battery pack, BMS, regulator, fuse, e-stop, charger', '1,100 – 2,200', '{{ }}'],
    ['Charging station: contacts, IR transmitter/receivers, LED', '700 – 1,500', '{{ }}'],
    ['Wearable glove: MCU, IMU, Li-Po, charger', '800 – 2,200', '{{ }}'],
    ['Chassis, box carrier, medicine box', '700 – 1,500', '{{ }}'],
    ['Cables, connectors, PCB, misc.', '1,100 – 2,200', '{{ }}'],
    ['**Total**', '**6,150 – 13,400 (target ≈ 9,500)**', '{{XXXX}}'],
], [5400, 2400, 1800], center_cols=(1, 2))
H3('2.5.3. Risks and How They Were Handled')
table(['Risk (from the plan)', 'What happened and how it was handled'], [
    ['Balance lost with the box on board', 'The speed loop sets the pitch reference, so the robot finds its own balance angle under load; tests were repeated with a load on the top deck (Figure 7c).'],
    ['Wrong motor or encoder direction', 'Directions were verified separately (encoders by hand, motors with the robot supported) before the first floor test; sign constants are documented in the firmware.'],
    ['Integration delays between modules', 'A single documented HTTP/WS API and a mock server let the glove and the app be developed in parallel with the robot.'],
    ['No Electrical Engineering member', 'Power and charging tasks were shared between EHM and KOM members; power circuits were reviewed with the advisor and lab staff.'],
    ['Li-ion battery hazard', 'BMS and e-stop installed before the first motor test; arming requires calibration and tilt < 15°; motors cut beyond 70°.'],
    ['Wireless link loss', 'Network control expires 2.5 s after the last heartbeat and Drive commands after 600 ms; the app shows LINK LOST after 2 s and reconnects.'],
    ['Camera measurement error', 'Fixed tripod, calibration at marker height, camera-moved warning, tape-measure check before tests.'],
], [3000, 6600])
H3('2.5.4. Contributions of Team Members')
P('As required by the course, the concrete contribution of every member is listed in Table 6.')
caption_table('Table 6. Contributions of team members')
table(['Member (Dept.)', 'Concrete contributions'], [
    ['Aziz Recep Özenç (BLM)',
     'Module D lead. Designed and implemented the Android monitoring and evaluation application: robot Wi-Fi API '
     '(session + WebSocket) client, camera pipeline (ArUco detection, floor homography, motion and direction '
     'classification), five task evaluators and thresholds, hash-chained record store, PDF export and the '
     'verification, marker and telemetry-analysis tools. Led the test protocol with the app (WP9, WP11) and software '
     'integration with the robot team (WP10).'],
    ['Yusuf Başar Gündüz (BLM)',
     'Module D co-developer: application screens and user experience, record store and chain verification, report '
     'export, unit tests and APK release (WP9). BOM and budget coordination (WP3), test-data analysis (WP11), report '
     'editor (WP12).'],
    ['Kürşad Aydoğan (KOM)',
     'Module A lead: MATLAB/Simulink model and controller gains, ESP32 robot firmware (200 Hz estimator, cascade '
     'controllers, Hold/Balance/Glove/Drive modes, calibration), robot HTTP/WebSocket API, embedded web interface and '
     'the mock API test server; firmware documentation (WP6, WP10). Chassis and power integration (WP4, WP5).'],
    ['Dilara İklima Gürer (EHM)',
     'Module B electronics and glove firmware: glove ESP32 and sensor board, Wi-Fi link to the robot API (WP7). '
     'Battery pack and BMS wiring, regulators, charging circuit and station power stage, hardware CHG/STAT LED, IR '
     'transmitter (WP4, WP8).'],
    ['Ahmed Ali Ahmed Elbala (BME)',
     'Module B sensing: IMU placement on the hand, user calibration, signal processing and gesture-to-command mapping, '
     'glove ergonomics and user safety (WP7). Medicine-box carrier and mechanical design (WP5); health, safety and '
     'ethics checks.'],
], [2300, 7300])

# ---- 3
H1('3. RESULTS')
H2('3.1. General Assessment')
P('Tests were carried out on a flat, hard, dry floor and recorded by the mobile application. A sub-test fails if the '
  'box falls, if any part other than the wheels touches the floor, or if the robot is touched. Table 7 gives the '
  'results of the final evaluation for the 20 sub-tests.')
caption_table('Table 7. Final evaluation results (each sub-test: PASS = 5 points, FAIL = 0)')
rub = [
    ('C1 Balance & motion', '1.1', '30 s static balance'), ('', '1.2', '~1 m forward + 3 s stop'),
    ('', '1.3', '~1 m backward + 3 s stop'), ('', '1.4', 'Recovery from ±10° within 10 s'),
    ('C2 Glove control', '2.1', 'Forward 0.5 m + stop (response ≤ 2 s)'), ('', '2.2', 'Backward 0.5 m + stop'),
    ('', '2.3', 'Turn left 90° + stop'), ('', '2.4', 'Turn right 90° + stop'),
    ('C3 Autonomous charging', '3.1', 'Detect and orient to the station'), ('', '3.2', 'Dock autonomously'),
    ('', '3.3', 'Charging starts and LED on within 5 s'), ('', '3.4', 'LED off ≤ 2 s when pulled away, on ≤ 5 s when re-docked'),
    ('C4 Mobile application', '4.1', '1 Hz battery and tilt telemetry, no gap > 2 s'),
    ('', '4.2', 'Motion and direction detection from the camera'), ('', '4.3', 'Automatic PASS/FAIL evaluation'),
    ('', '4.4', 'Unmodifiable record (video / time-stamped log)'), ('C5 Integrated task', '5.1–5.4', 'Full mission, 4 repetitions'),
]
table(['Criterion', 'No', 'Sub-test', 'Result'], [list(r) + ['{{ }}'] for r in rub] + [['**Total**', '', '', '{{XX/100}}']],
      [2300, 900, 4800, 1600], center_cols=(1, 3))

H2('3.2. Balance and Motion Results')
P('Figure 7 shows frames from the test videos recorded on 10 and 15 December 2026. After the first bench trials with '
  'the ESP32 tethered by USB (Figure 2a), the robot balanced freely on a tiled floor (Figure 7a). When it was pushed by '
  'hand it leaned, drove its wheels under the centre of mass and returned to upright without falling (Figure 7b). With '
  'an additional load on the upper deck it again settled at a new balance angle and stayed upright (Figure 7c). In the '
  'rubric tests the robot balanced for 30 s with a maximum drift of {{X.X}} cm, travelled {{X.XX}} m forward and '
  '{{X.XX}} m backward with a 3 s stop, and recovered from +10° and −10° in {{X.X}} s and {{X.X}} s.')
figure('fig_tests.jpg', 6.2, 'Balance tests: (a) free balance on a tiled floor; (b) recovery after a hand push; '
       '(c) balance with a load on the upper deck')
H2('3.3. Glove Control Results')
P('In Glove mode each forward or backward command moves the robot 0.5 m and each left or right command turns it 90°, '
  'and a command counts as finished when the robot has held its target for 0.5 s (tolerances 0.01 m, 1°). In the tests '
  'the response time from gesture to wheel motion was {{XXX}} ms on average (requirement ≤ 2 s), and the robot moved '
  '{{0.XX}} m forward and {{0.XX}} m backward and turned {{XX}}° left and {{XX}}° right, as measured by the application.')
H2('3.4. Autonomous Charging Results')
P('{{Results of station detection, docking, charge start time (≤ 5 s) and LED off/on times (≤ 2 s / ≤ 5 s).}}')
H2('3.5. Mobile Application Results')
P('The robot API client was tested against the team’s mock API server. From a PC on the same network the WebSocket '
  'delivered 601 state messages in 60 s with a largest gap of 0.17 s. On the test phone (realme 11, Android 15) the '
  'application received the stream at about 10 Hz (601 messages in 60 s in one run) and displayed the robot state '
  'correctly (Figure 6). Over the internet path to the mock server the socket occasionally stalled for a few seconds; '
  'with the HTTP polling fallback the telemetry continued with a mean period of about 0.3–0.5 s, still within the '
  '1 Hz requirement. On the robot’s own Wi-Fi network only the base address changes. The camera pipeline ran at 13–30 frames per second at 1280 × 960 while recording video. Distance '
  'measured by the app against a tape measure at 0.5, 1.0 and 1.5 m showed errors of {{±X}}, {{±X}} and {{±X}} cm '
  '(requirement < ±5 cm). All 23 unit tests of the evaluation logic, the hash chain and the robot API parser passed. '
  'In a tamper test, one byte of a stored record was changed outside the app; “Verify chain” reported the broken '
  'record immediately, which confirms that results cannot be edited without detection.')
H2('3.6. Integrated Task Results')
P('The integrated mission consists of 5 s static balance with the box, glove-guided movement of about 1 m with a turn, '
  'a 5 s hold at the target, approach and docking, and charging within 5 s. It succeeded {{X}}/4 times in the final '
  'evaluation. {{If a run failed: the step and the cause shown in the app record.}}')
H2('3.7. Overall Conclusion and Future Studies')
P('The project showed that an actively balancing two-wheeled robot built from common, low-cost parts can keep its '
  'balance under load and recover from disturbances, and that a single, documented Wi-Fi API lets a glove, a robot and '
  'a phone developed by different disciplines work together. Developing against a mock server and using the mobile '
  'application as an objective referee made integration faster and the results trustworthy.')
P('Future work includes publishing battery voltage and charging state in the robot telemetry, completing infrared '
  'docking in the firmware, replacing the cascade with an LQR or model-predictive controller, adding obstacle sensing '
  'and indoor localisation so that the robot can reach the target without manual guidance, and replacing ArUco '
  'markers with marker-free tracking.')

# ---- references (not boxed, like the sample)
H1('REFERENCES')
for r in [
    'Åström, K. J., & Murray, R. M. (2008). Feedback systems: An introduction for scientists and engineers. Princeton University Press.',
    'Bradski, G. (2000). The OpenCV library. Dr. Dobb’s Journal of Software Tools, 25(11), 120–125.',
    'Garrido-Jurado, S., Muñoz-Salinas, R., Madrid-Cuevas, F. J., & Marín-Jiménez, M. J. (2014). Automatic generation and detection of highly reliable fiducial markers under occlusion. Pattern Recognition, 47(6), 2280–2292. https://doi.org/10.1016/j.patcog.2014.01.005',
    'Grasser, F., D’Arrigo, A., Colombi, S., & Rufer, A. C. (2002). JOE: A mobile, inverted pendulum. IEEE Transactions on Industrial Electronics, 49(1), 107–114. https://doi.org/10.1109/41.982254',
    'Haber, S., & Stornetta, W. S. (1991). How to time-stamp a digital document. Journal of Cryptology, 3(2), 99–111. https://doi.org/10.1007/BF00196791',
    'Hartley, R., & Zisserman, A. (2004). Multiple view geometry in computer vision (2nd ed.). Cambridge University Press.',
    'Kim, Y., Kim, S. H., & Kwak, Y. K. (2005). Dynamic analysis of a nonholonomic two-wheeled inverted pendulum robot. Journal of Intelligent and Robotic Systems, 44(1), 25–46.',
    'Mahony, R., Hamel, T., & Pflimlin, J.-M. (2008). Nonlinear complementary filters on the special orthogonal group. IEEE Transactions on Automatic Control, 53(5), 1203–1218. https://doi.org/10.1109/TAC.2008.923738',
    'National Institute of Standards and Technology. (2015). Secure Hash Standard (SHS) (FIPS PUB 180-4). https://doi.org/10.6028/NIST.FIPS.180-4',
    'United Nations. (2019). World population ageing 2019. Department of Economic and Social Affairs.',
    'World Health Organization. (2015). World report on ageing and health. WHO Press.',
]:
    outside(para(r, 'both', 80, 0, 18))
flush()

# ---------------- write ----------------
newdoc = head + cover + ''.join(BODY) + sect + '</w:body></w:document>'
open(os.path.join(TMP, 'word/document.xml'), 'w', encoding='utf8').write(newdoc)
open(rels_path, 'w', encoding='utf8').write(rels)
f = os.path.join(TMP, 'word/footer1.xml')
ft = open(f, encoding='utf8').read().replace('FR-1558', 'FR-1557')
assert 'FR-1557' in ft
open(f, 'w', encoding='utf8').write(ft)
core = os.path.join(TMP, 'docProps/core.xml')
c = re.sub(r'<dc:title>.*?</dc:title>', '<dc:title>CDTP Final Report</dc:title>', open(core, encoding='utf8').read())
open(core, 'w', encoding='utf8').write(c)
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    order = ['[Content_Types].xml']
    for root, _, files in os.walk(TMP):
        for fn in files:
            rel = os.path.relpath(os.path.join(root, fn), TMP).replace('\\', '/')
            if rel not in order:
                order.append(rel)
    for rel in order:
        z.write(os.path.join(TMP, rel), rel)
shutil.rmtree(TMP)
print('written', OUT, 'figures:', FIG[0])
