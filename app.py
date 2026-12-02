import os
import re
import html
import tempfile
from io import BytesIO
from pathlib import Path

import streamlit as st
from PIL import Image as PILImage
from google import genai
from google.genai import types
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
    Table, TableStyle, HRFlowable,
)

# ============================================================
# AI INTERIOR DESIGNER — TOKENIZERS
# ============================================================

st.set_page_config(
    page_title="AI Interior Designer | Tokenizers",
    page_icon="🏛️",
    layout="wide",
)

# -------------------- PDF FONT --------------------
PDF_FONT = "Helvetica"

FONT_CANDIDATES = [
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf"),
    Path(__file__).resolve().parent / "DejaVuSans.ttf",
]

for font_path in FONT_CANDIDATES:
    if font_path.exists() and font_path.stat().st_size > 10_000:
        try:
            pdfmetrics.registerFont(TTFont("DejaVu", str(font_path)))
            pdfmetrics.registerFontFamily(
                "DejaVu",
                normal="DejaVu",
                bold="DejaVu",
                italic="DejaVu",
                boldItalic="DejaVu"
            )
            PDF_FONT = "DejaVu"
            break
        except Exception:
            pass


def get_secret(name):
    try:
        value = st.secrets.get(name, "")
        if value:
            return str(value).strip()
    except Exception:
        pass

    return os.getenv(name, "").strip()


GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
HF_TOKEN = get_secret("HF_TOKEN")


# -------------------- PDF HELPERS --------------------

def safe_paragraph(value, style):
    text = html.escape(str(value or ""))
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*(.+?)\*", r"<i>\1</i>", text)

    return Paragraph(text.replace("\n", "<br/>"), style)


def build_pdf(result_text, photo_bytes, render_bytes, meta):
    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="AI Interior Designer — дизайн-проект",
        author="Команда Tokenizers",
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CoverTitle",
        parent=styles["Title"],
        fontName=PDF_FONT,
        fontSize=23,
        leading=29,
        textColor=colors.HexColor("#304B40"),
        alignment=TA_CENTER,
        spaceAfter=10,
    )

    heading = ParagraphStyle(
        "ProjectHeading",
        parent=styles["Heading2"],
        fontName=PDF_FONT,
        fontSize=13,
        leading=18,
        textColor=colors.HexColor("#304B40"),
        spaceBefore=12,
        spaceAfter=7,
    )

    body = ParagraphStyle(
        "ProjectBody",
        parent=styles["BodyText"],
        fontName=PDF_FONT,
        fontSize=9,
        leading=14,
        textColor=colors.HexColor("#303630"),
        spaceAfter=6,
        alignment=TA_LEFT,
    )

    small = ParagraphStyle(
        "Small",
        parent=body,
        fontSize=8,
        leading=11
    )

    story = [
        Spacer(1, 15 * mm),
        Paragraph("AI INTERIOR DESIGNER", title_style),
        Paragraph("ПРОФЕССИОНАЛЬНЫЙ ДИЗАЙН-ПРОЕКТ", small),
        Spacer(1, 8 * mm)
    ]

    rows = [
        ["Команда", "Tokenizers"],
        ["Группа", "АЖиОЗ 25-04"],
        ["Тип помещения", meta.get("room", "")],
        ["Стиль", meta.get("style", "")],
        ["Размеры", meta.get("dimensions", "")],
        [
            "Бюджет",
            f"{int(meta.get('budget', 0)):,} тенге".replace(",", " ")
        ],
    ]

    table = Table(
        rows,
        colWidths=[42 * mm, 112 * mm],
        hAlign="CENTER"
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E7E8DF")),
        ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#F7F5F0")),
        ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#D5CBC1")),
        ("FONTNAME", (0, 0), (-1, -1), PDF_FONT),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))

    story.extend([table, Spacer(1, 8 * mm)])

    if meta.get("needs"):
        story.extend([
            Paragraph("Пожелания заказчика", heading),
            safe_paragraph(meta["needs"], body)
        ])

    if photo_bytes:
        try:
            im = PILImage.open(BytesIO(photo_bytes)).convert("RGB")
            im.thumbnail((1100, 800))

            b = BytesIO()
            im.save(b, format="JPEG", quality=85)
            b.seek(0)

            story.extend([
                Paragraph("Исходная фотография", heading),
                Image(
                    b,
                    width=145 * mm,
                    height=95 * mm,
                    kind="proportional"
                )
            ])
        except Exception:
            pass

    if render_bytes:
        story.extend([
            PageBreak(),
            Paragraph("ВИЗУАЛИЗАЦИЯ ИНТЕРЬЕРА", heading)
        ])

        try:
            im = PILImage.open(BytesIO(render_bytes)).convert("RGB")
            im.thumbnail((1200, 1200))

            b = BytesIO()
            im.save(b, format="JPEG", quality=90)
            b.seek(0)

            story.append(
                Image(
                    b,
                    width=165 * mm,
                    height=220 * mm,
                    kind="proportional"
                )
            )
        except Exception:
            pass

    story.extend([
        PageBreak(),
        Paragraph("ДИЗАЙН-КОНЦЕПЦИЯ", heading)
    ])

    for line in (result_text or "").splitlines():
        clean = line.strip()

        if not clean or re.fullmatch(r"[-*_ ]{3,}", clean):
            continue

        if clean.startswith("#"):
            story.append(
                Paragraph(html.escape(clean.lstrip("# ")), heading)
            )
        elif clean.startswith("|"):
            story.append(
                safe_paragraph(
                    clean.replace("|", "   •   ").strip(" •"),
                    body
                )
            )
        else:
            story.append(safe_paragraph(clean, body))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont(PDF_FONT, 8)
        canvas.setFillColor(colors.HexColor("#718575"))

        canvas.drawString(
            18 * mm,
            10 * mm,
            "AI Interior Designer | Tokenizers"
        )

        canvas.drawRightString(
            A4[0] - 18 * mm,
            10 * mm,
            f"Страница {document.page}"
        )

        canvas.restoreState()

    doc.build(
        story,
        onFirstPage=footer,
        onLaterPages=footer
    )

    buffer.seek(0)

    return buffer.getvalue()


# -------------------- FREE TEXT AI --------------------

def generate_design(photo_bytes, photo_type, meta):
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "Не найден GEMINI_API_KEY. Добавьте бесплатный ключ Google AI Studio "
            "в Secrets Codespaces с именем GEMINI_API_KEY."
        )

    client = genai.Client(api_key=GEMINI_API_KEY)

    prompt = f"""
Ты профессиональный архитектор и дизайнер интерьера.
Изучи фотографию комнаты и создай конкретный, реалистичный
дизайн-проект на русском языке.

Не выдумывай точные размеры по фото и не обещай сохранить
конструктив, который невозможно проверить.

Тип помещения: {meta['room']}
Стиль: {meta['style']}
Размеры: {meta['dimensions']}
Бюджет: {meta['budget']} тенге
Пожелания: {meta['needs']}
Дополнительные требования: {meta['extra']}

Структура ответа:

1. Анализ исходного помещения
2. Главная дизайн-концепция
3. Планировочные решения и зонирование
4. Цветовая палитра (название и HEX-коды)
5. Материалы отделки
6. Мебель и освещение с примерными ценами в тенге
7. Предварительная смета:
   позиция, количество/объём, ориентировочная цена, сумма
8. Практические рекомендации

Смета не должна превышать бюджет.
Если невозможно уложиться, прямо укажи это и предложи приоритеты.

Цены обозначай как ориентировочные,
а не как проверенные предложения магазинов.

Пиши профессионально, понятно и подробно.
Не используй слишком широкие Markdown-таблицы.
Можно использовать компактный список расходов.
"""

    image = PILImage.open(BytesIO(photo_bytes)).convert("RGB")
    image.thumbnail((1280, 1280))

    b = BytesIO()
    image.save(b, format="JPEG", quality=82)

    part = types.Part.from_bytes(
        data=b.getvalue(),
        mime_type="image/jpeg"
    )

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=[prompt, part],
    )

    if not response.text:
        raise RuntimeError(
            "ИИ вернул пустой ответ. Попробуйте ещё раз позже."
        )

    return response.text


# -------------------- FREE IMAGE GENERATION --------------------

def _find_image_file(value):
    if isinstance(value, (list, tuple)):
        for item in value:
            found = _find_image_file(item)
            if found:
                return found

    elif isinstance(value, dict):
        for key in ("path", "name", "image"):
            if key in value:
                found = _find_image_file(value[key])
                if found:
                    return found

        for item in value.values():
            found = _find_image_file(item)
            if found:
                return found

    elif isinstance(value, str) and os.path.isfile(value):
        return value

    return None


def generate_free_visual(prompt):
    """
    Запускает публичный Hugging Face Space.
    Очередь и квота зависят от доступности Space.
    """

    try:
        from gradio_client import Client
    except ImportError as exc:
        raise RuntimeError(
            "Не установлен gradio_client. "
            "Обновите requirements.txt и перезапустите приложение."
        ) from exc

    space_id = "stabilityai/stable-diffusion-3.5-large"

    # ИСПРАВЛЕНО: используется token, а не hf_token
    client = Client(
        space_id,
        token=HF_TOKEN or None,
        verbose=False
    )

    api = client.view_api(return_format="dict")
    endpoints = api.get("named_endpoints") or {}

    if not endpoints:
        raise RuntimeError(
            "У публичного Space сейчас нет доступного API. "
            "Попробуйте позже."
        )

    endpoint_name = None
    endpoint_info = None

    for name, info in endpoints.items():
        label = (
            str(name) + " " +
            str(info.get("description", ""))
        ).lower()

        if any(
            word in label
            for word in ("generate", "infer", "predict", "run")
        ):
            endpoint_name = name
            endpoint_info = info
            break

    if endpoint_info is None:
        endpoint_name, endpoint_info = next(iter(endpoints.items()))

    parameters = endpoint_info.get("parameters", [])

    args = []
    prompt_used = False

    for index, parameter in enumerate(parameters):
        name = str(
            parameter.get("parameter_name")
            or parameter.get("label")
            or f"arg{index}"
        ).lower()

        default = parameter.get("parameter_default")

        if (
            any(word in name for word in ("prompt", "description", "text"))
            and "negative" not in name
        ):
            args.append(prompt)
            prompt_used = True

        elif "negative" in name:
            args.append(
                "blurry, low quality, distorted perspective, "
                "text, watermark, people"
            )

        elif "width" in name:
            args.append(768)

        elif "height" in name:
            args.append(768)

        elif "step" in name:
            args.append(28)

        elif "guidance" in name or "scale" in name:
            args.append(4.0)

        elif "seed" in name:
            args.append(42)

        elif "random" in name:
            args.append(True)

        elif default is not None:
            args.append(default)

        else:
            args.append(None)

    if not prompt_used:
        if args:
            args[0] = prompt
        else:
            args = [prompt]

    job = client.submit(
        *args,
        api_name=endpoint_name
    )

    result = job.result(timeout=240)

    image_path = _find_image_file(result)

    if image_path:
        return Path(image_path).read_bytes()

    candidates = (
        result
        if isinstance(result, (list, tuple))
        else [result]
    )

    for candidate in candidates:
        if isinstance(candidate, PILImage.Image):
            out = BytesIO()
            candidate.save(out, format="PNG")
            return out.getvalue()

    raise RuntimeError(
        "Space ответил, но не вернул файл изображения. "
        "Проверьте API Space и повторите попытку."
    )


# -------------------- VISUAL DESIGN --------------------

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Playfair+Display:wght@500;600;700&display=swap');

:root {
    --paper: #F5F2EB;
    --surface: #FFFEFA;
    --ink: #26332D;
    --muted: #788078;
    --sage: #718575;
    --dark: #344B40;
    --line: #E3DED3;
}

.stApp {
    background: var(--paper);
    color: var(--ink);
    font-family: 'DM Sans', sans-serif;
}

.block-container {
    max-width: 1260px;
    padding-top: 2rem;
    padding-bottom: 3rem;
}

[data-testid="stHeader"] {
    background: rgba(245,242,235,.9);
}

[data-testid="stSidebar"] {
    background: #EEECE5;
    border-right: 1px solid var(--line);
}

[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
h1, h2 {
    font-family: 'Playfair Display', serif;
    color: var(--ink);
}

h1 {
    font-size: clamp(2.4rem,4vw,4.1rem)!important;
    line-height: 1.08!important;
}

.hero {
    padding: 42px;
    border: 1px solid #DCD9CE;
    border-radius: 24px;
    background: linear-gradient(
        115deg,
        #E8E9DF,
        #F4F0E7 58%,
        #E2E7DE
    );
}

.hero-kicker,
.section-kicker {
    color: #7D8C80;
    font-size: .72rem;
    letter-spacing: .16em;
    text-transform: uppercase;
    font-weight: 700;
}

.hero p {
    max-width: 760px;
    line-height: 1.7;
    color: #58655C;
    font-size: 1.03rem;
}

.stButton>button,
.stDownloadButton>button {
    background: #344B40;
    color: white;
    border: 0;
    border-radius: 11px;
    min-height: 47px;
    font-weight: 700;
}

.stButton>button:hover,
.stDownloadButton>button:hover {
    background: #526B5B;
    color: white;
}

[data-testid="stVerticalBlockBorderWrapper"] {
    border: 1px solid var(--line);
    border-radius: 17px;
    background: #FFFEFA;
}

[data-testid="stFileUploader"] {
    background: #F8F7F1;
    border: 1px dashed #B9C2B6;
    border-radius: 13px;
    padding: 10px;
}

[data-testid="stImage"] img {
    border-radius: 14px;
}

hr {
    border-color: var(--line)!important;
}

.footer-note {
    text-align: center;
    color: #92978E;
    font-size: .78rem;
    letter-spacing: .04em;
    padding: 20px 0 4px;
}
</style>
""", unsafe_allow_html=True)


# -------------------- SIDEBAR --------------------

st.sidebar.title("🏛️ AI INTERIOR")
st.sidebar.caption(
    "Интеллектуальный помощник по дизайну интерьера"
)

st.sidebar.markdown("---")

st.sidebar.write("**Команда:** Tokenizers")
st.sidebar.write("**Группа:** АЖиОЗ 25-04")

st.sidebar.markdown("---")

st.sidebar.info(
    "Загрузите фотографию комнаты, укажите параметры "
    "и получите индивидуальную дизайн-концепцию."
)

st.sidebar.caption(
    "Текстовый анализ: Gemini 3.5 Flash-Lite · "
    "Визуализация: Stable Diffusion 3.5"
)


# -------------------- MAIN PAGE --------------------

st.markdown("""
<div class="hero">
    <div class="hero-kicker">
        INTERIOR CONCEPT STUDIO · 2026
    </div>

        Преобразуйте фотографию комнаты в продуманную
        интерьерную концепцию: от планировки и материалов
        до палитры, сметы и визуального образа.
    
</div>
""", unsafe_allow_html=True)

st.write("")

st.markdown(
    '<div class="section-kicker">Ваш проект начинается здесь</div>',
    unsafe_allow_html=True
)


# -------------------- INPUT FORM --------------------

left, right = st.columns(2)

with left:
    with st.container(border=True):
        st.markdown(
            '<div class="section-kicker">Шаг 01</div>',
            unsafe_allow_html=True
        )

        st.subheader("Анализ помещения")

        photo = st.file_uploader(
            "Загрузите фотографию комнаты",
            type=["jpg", "jpeg", "png"]
        )

        if photo:
            st.image(
                photo,
                caption="Ваше помещение",
                use_container_width=True
            )

        room = st.selectbox(
            "Тип помещения",
            [
                "Гостиная",
                "Спальня",
                "Кухня",
                "Детская",
                "Прихожая",
                "Ванная",
                "Студия"
            ]
        )

        style = st.selectbox(
            "Стиль интерьера",
            [
                "Современный минимализм",
                "Japandi",
                "Скандинавский",
                "Лофт",
                "Современная классика",
                "Эко-стиль"
            ]
        )

        dimensions = st.text_input(
            "Размеры помещения",
            placeholder="Например: 4 × 5 метров"
        )


with right:
    with st.container(border=True):
        st.markdown(
            '<div class="section-kicker">Шаг 02</div>',
            unsafe_allow_html=True
        )

        st.subheader("Бюджет и пожелания")

        budget = st.number_input(
            "Бюджет (тенге)",
            min_value=0,
            value=1500000,
            step=50000
        )

        needs = st.text_area(
            "Ваши пожелания",
            placeholder=(
                "Например: больше свободного пространства, "
                "место для хранения..."
            )
        )

        extra = st.text_area(
            "Дополнительные требования",
            placeholder=(
                "Например: светлые стены, деревянная мебель..."
            )
        )


meta = {
    "room": room,
    "style": style,
    "dimensions": dimensions,
    "budget": int(budget),
    "needs": needs,
    "extra": extra
}


# -------------------- SERVICE STATUS --------------------

st.markdown(
    '<div class="section-kicker">Подключение сервисов</div>',
    unsafe_allow_html=True
)

if GEMINI_API_KEY:
    st.success(
        "Текстовый ИИ подключён "
        "(Gemini 3.5 Flash-Lite, бесплатный тариф "
        "при доступности квоты)."
    )
else:
    st.warning(
        "Добавьте GEMINI_API_KEY в Codespaces Secrets. "
        "Ключ можно создать бесплатно в Google AI Studio."
    )

st.info(
    "Генерация изображения использует публичный "
    "Hugging Face Space. Возможны очередь, дневная квота "
    "или временная недоступность."
)


# -------------------- GENERATE DESIGN --------------------

if st.button(
    "✦ Создать дизайн-концепцию",
    use_container_width=True
):

    if photo is None:
        st.error("Сначала загрузите фотографию помещения.")

    elif not dimensions.strip():
        st.error("Укажите размеры помещения.")

    elif budget <= 0:
        st.error("Укажите бюджет.")

    else:
        try:
            with st.spinner(
                "ИИ анализирует фотографию и готовит дизайн-проект..."
            ):
                photo_bytes = photo.getvalue()

                result_text = generate_design(
                    photo_bytes,
                    photo.type or "image/jpeg",
                    meta
                )

                st.session_state["result"] = result_text
                st.session_state["photo_bytes"] = photo_bytes
                st.session_state["photo_type"] = (
                    photo.type or "image/jpeg"
                )
                st.session_state["project_meta"] = meta

                st.session_state.pop("render_bytes", None)

            st.success("Дизайн-концепция готова!")

        except Exception as error:
            st.error("Не удалось создать дизайн-концепцию.")
            st.error(str(error))


# -------------------- RESULTS + IMAGE + PDF --------------------

if st.session_state.get("result"):

    st.markdown("---")

    st.markdown(
        '<div class="section-kicker">Шаг 03 · Результат</div>',
        unsafe_allow_html=True
    )

    st.subheader("Ваша дизайн-концепция")

    st.markdown(st.session_state["result"])

    saved_meta = st.session_state.get("project_meta", meta)

    st.markdown(
        '<div class="section-kicker">Шаг 04 · Образ после ремонта</div>',
        unsafe_allow_html=True
    )

    st.subheader("Визуализация готового интерьера")

    st.caption(
        "Модель создаёт новую концептуальную картинку "
        "по рекомендациям ИИ. Это визуальный эскиз, "
        "а не точная архитектурная реконструкция исходной комнаты."
    )

    if st.button(
        "🖼️ Создать визуализацию интерьера",
        use_container_width=True
    ):

        try:
            design_prompt = f"""
Photorealistic professional interior architecture visualization,
{saved_meta.get('room')} interior in {saved_meta.get('style')} style,
room dimensions {saved_meta.get('dimensions')}.

Design brief:
{st.session_state['result'][:4500]}

Client wishes:
{saved_meta.get('needs')}

Additional requirements:
{saved_meta.get('extra')}

Beautiful coherent interior, realistic materials,
natural daylight, architectural photography,
wide angle interior view, no people, no text,
no logos, no watermark, no collage.
"""

            with st.spinner(
                "Бесплатная модель Stable Diffusion создаёт визуализацию. "
                "Может потребоваться ожидание в очереди..."
            ):
                st.session_state["render_bytes"] = (
                    generate_free_visual(design_prompt)
                )

            st.success("Визуализация готова!")

        except Exception as error:
            st.error(
                "Бесплатный сервер генерации сейчас недоступен "
                "или исчерпал квоту."
            )

            st.warning(str(error))

            st.info(
                "Попробуйте позже. "
                "Текстовая концепция и PDF остаются доступными."
            )


    # -------------------- SHOW IMAGE --------------------

    if st.session_state.get("render_bytes"):

        st.image(
            st.session_state["render_bytes"],
            caption="Концептуальная визуализация интерьера",
            use_container_width=True
        )

        st.download_button(
            "Скачать визуализацию",
            data=st.session_state["render_bytes"],
            file_name="Tokenizers_Interior_Render.png",
            mime="image/png",
            use_container_width=True
        )


    # -------------------- PDF EXPORT --------------------

    try:
        pdf_bytes = build_pdf(
            st.session_state["result"],
            st.session_state.get("photo_bytes"),
            st.session_state.get("render_bytes"),
            saved_meta,
        )

        st.download_button(
            "📄 Скачать PDF-дизайн-проект",
            data=pdf_bytes,
            file_name="Tokenizers_Interior_Design.pdf",
            mime="application/pdf",
            use_container_width=True
        )

        st.caption(
            "PDF содержит титульную страницу, исходную фотографию, "
            "дизайн-концепцию и визуализацию, если она создана."
        )

    except Exception as error:
        st.error("Не удалось сформировать PDF.")
        st.exception(error)


# -------------------- FOOTER --------------------

st.markdown("---")

st.markdown(
    '<div class="footer-note">'
    'AI INTERIOR DESIGNER · TOKENIZERS · АЖиОЗ 25-04 · 2026'
    '</div>',
    unsafe_allow_html=True
)