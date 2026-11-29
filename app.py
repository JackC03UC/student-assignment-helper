import io
import os
import requests
from dotenv import load_dotenv
from flask import Flask, render_template_string, request, jsonify

# ---------- 1. Settings ----------
load_dotenv()                                              # reads .env from this folder, if it exists
key = os.environ.get("BEARCAT_KEY", "")                    # new: the key lives in .env, not in this file

url = "https://apim-azr-ue2-bgpt-prd-ucin.azure-api.net/openai/deployments/gpt-5.4-ptu/chat/completions?api-version=2024-10-21"
NO_ANSWER = "The file does not answer this question."
instructions = (
    "Answer the question in plain sentences, using the files and pictures below. You may summarize, explain, and combine parts of them.\n"
    "Only if nothing in the files or pictures is related to the question, reply with exactly this sentence: " + NO_ANSWER
)


# ---------- 2. Read: any file -> text (Week 9) ----------
def read_any(filename, data):
    """data is the raw bytes of the file. Return the text inside it."""
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))       # treat the bytes as a file
        text = ""
        for page in reader.pages:
            text = text + page.extract_text() + "\n"
        return text
    if name.endswith(".docx"):
        import docx
        document = docx.Document(io.BytesIO(data))
        text = ""
        for paragraph in document.paragraphs:
            text = text + paragraph.text + "\n"
        return text + "\n".join(" | ".join(cell.text for cell in row.cells) for table in document.tables for row in table.rows)   # tables too
    return data.decode("utf-8", errors="replace")  # .txt .csv .md: the bytes already are text


# ---------- 3. Ask: send the text of every file, every picture, and the question to GPT-5.4 (Weeks 7 and 10) ----------
def ask_files(file_texts, pictures, prompt):
    """file_texts is a list of (file name, text); pictures is a list of picture parts (Part 6). The model reads all of it."""
    if key in ("", "PASTE-YOUR-KEY-HERE"):                # new: no key in .env, so say so. Keep PASTE-YOUR-KEY-HERE on this line
        return "No key found. Copy .env.example to .env and put your key after BEARCAT_KEY="
    context = ""
    for name, text in file_texts:
        context = context + "File: " + name + "\n" + text + "\n\n"
    payload = {
        "model": "gpt-5.4-ptu",
        "messages": [{"role": "system", "content": instructions}, {"role": "user", "content": [{"type": "text", "text": "Files:\n" + context + "Question: " + prompt}] + pictures}],
        "max_completion_tokens": 2000
    }
    response = requests.post(url, headers={"api-key": key}, json=payload)
    data = response.json() if "json" in response.headers.get("Content-Type", "") else {}   # some errors are not JSON
    if "choices" not in data:
        return "The API said no (status " + str(response.status_code) + "): " + (str(data) if data else response.text[:300])
    return data["choices"][0]["message"]["content"]


# ---------- 4. The web app: three pages and a health check ----------
app = Flask(__name__, static_folder="public", static_url_path="")   # new: public/hero.png is at /hero.png


@app.route("/")
def home():
    return render_template_string(LANDING_PAGE)            # new: the first page people see


@app.route("/start")
def start():
    return render_template_string(INDEX_PAGE)              # the form (it was at / in Week 10)


@app.route("/about")
def about():
    return render_template_string(ABOUT_PAGE)            # Lab 12 bonus: the About page


@app.route("/health")
def health():
    return jsonify({"status": "ok", "message": "Week 11 app is running."})


@app.route("/ask", methods=["POST"])
def ask():
    prompt = request.form.get("prompt", "").strip()
    uploads = [u for u in request.files.getlist("file") if u.filename != ""]   # one or more files
    if prompt == "" or uploads == []:
        return render_template_string(RESULT_PAGE, files=[], prompt=prompt,
                                      answer="Choose at least one file and type a question first.")
    file_texts, pictures, no_text = sort_uploads(uploads)   # text from files, pictures stay pictures (Part 6)
    if no_text != "":                                       # Week 5: say so, instead of sending an empty file
        return render_template_string(RESULT_PAGE, files=[no_text], prompt=prompt, answer="No text found in " + no_text + ". If it is a scan, upload a screenshot of the page instead.")
    answer = ask_files(file_texts, pictures, prompt)        # the model reads every file and every picture
    return render_template_string(RESULT_PAGE, files=[u.filename for u in uploads], prompt=prompt, answer=answer)


# ---------- 5. The pages: how they look (STYLE) and what they say ----------
# Change STYLE or a page, save, and refresh the browser.
# Asking BearcatGPT for help? Paste this part. Your key is in .env, not here.

STYLE = """
/* Make it yours: change these values first. */
:root {
  --brand: #1f4e9c;      /* your project's color: header, buttons, links */
  --accent: #f2a900;     /* gold highlight: numbers, the second button's border */
  --page: #f4f7fc;       /* the page background */
  --text: #1b2a4a;       /* normal text */
  --muted: #5f6b7d;      /* small, less important text */
  --soft: #e6eefa;       /* light blue boxes */
}

/* One readable column in the middle of the page */
body {
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
  color: var(--text);
  background: var(--page);
  max-width: 960px;
  margin: 0 auto;
  padding: 0 20px 40px;
  line-height: 1.55;
}

/* A bar at the top of every page */
.nav { display: flex; flex-wrap: wrap; gap: 18px; padding: 14px 0; font-weight: bold; }
.nav a { color: var(--brand); text-decoration: none; }
.nav a:hover { text-decoration: underline; }

/* The landing page's white top bar: app name on the left, links on the right */
.topbar {
  display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;
  background: white; border-radius: 0 0 14px 14px; padding: 0 22px; margin-bottom: 28px;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}
.brand-name { font-weight: 800; font-size: 18px; color: var(--brand); }

/* The header on /start and the answer page: the biggest thing on the page says what the app is */
.header {
  background: var(--brand);
  color: white;
  padding: 20px 24px;
  border-radius: 12px;
  margin-bottom: 24px;
}
.header h1 { margin: 0 0 4px; }
.header p { margin: 0; }

/* The landing page hero: words and buttons on the left, the picture on the right */
.hero-wrap { display: flex; gap: 28px; align-items: center; margin-bottom: 36px; }
.hero-text { flex: 1; }
.hero-text h1 { font-size: 40px; line-height: 1.15; margin: 0 0 12px; color: var(--brand); }
.hero-text p { font-size: 19px; margin: 0 0 8px; }
.hero-wrap .hero { flex: 1; min-width: 0; margin-bottom: 0; }
.hero { width: 100%; border-radius: 14px; margin-bottom: 24px; display: block; box-shadow: 0 6px 18px rgba(31, 78, 156, 0.18); }
.hero-buttons { display: flex; gap: 12px; flex-wrap: wrap; }

/* Cards: a white box groups things that belong together */
.card {
  background: white;
  border-radius: 12px;
  padding: 20px 24px;
  margin-bottom: 24px;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.1);
}
.section-title { font-size: 26px; margin: 8px 0 14px; }
.features { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-bottom: 36px; }
.feature { margin-bottom: 0; border-top: 5px solid var(--brand); }
.feature h3 { margin: 0 0 6px; }
.feature p { margin: 0; }

/* Three numbered steps */
.steps { display: flex; gap: 12px; flex-wrap: wrap; margin: 16px 0; }
.step { flex: 1; min-width: 160px; background: var(--page); border-radius: 10px; padding: 12px 14px; }
.num {
  display: inline-block; width: 34px; height: 34px; line-height: 34px; text-align: center;
  border-radius: 50%; background: var(--accent); color: var(--text); font-weight: 800; margin-bottom: 8px;
}

/* What a new user should know */
.limits { background: var(--soft); border-left: 6px solid var(--accent); }
.limits ul { margin: 8px 0 0; padding-left: 20px; }

label { display: block; font-weight: bold; margin: 12px 0 6px; }
input, textarea { width: 100%; box-sizing: border-box; font: inherit; padding: 8px; }
button, .button {
  display: inline-block;
  margin-top: 16px;
  background: var(--brand);
  color: white;
  border: none;
  border-radius: 8px;
  padding: 10px 20px;
  font: inherit;
  font-weight: bold;
  text-decoration: none;
  text-align: center;
  box-sizing: border-box;
}
.button-outline { background: white; color: var(--brand); border: 2px solid var(--accent); }
.answer { font-size: 18px; white-space: pre-wrap; border-left: 6px solid var(--brand); }
.note { color: var(--muted); font-size: 14px; }
.footer { border-top: 1px solid #d3deef; margin-top: 32px; padding-top: 14px; }

/* On a phone (720 pixels or less): one column, buttons as wide as the screen */
@media (max-width: 720px) {
  .hero-wrap { flex-direction: column; }
  .hero-text h1 { font-size: 32px; }
  .features { grid-template-columns: 1fr; }
  .steps { flex-direction: column; }
  .hero-buttons { flex-direction: column; gap: 0; }
  button, .button { display: block; width: 100%; }
}
"""

# The landing page: what the app is, who it is for, and one button to start. Make every line yours.
LANDING_PAGE = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Student Assignment Helper</title>
    <style>""" + STYLE + """</style>
  </head>
  <body>
    <div class="topbar">
      <span class="brand-name">&#128218; Student Assignment Helper</span>
      <nav class="nav"><a href="/">Home</a><a href="/start">Ask a question</a><a href="/about">About</a></nav>
    </div>

    <section class="hero-wrap">
      <div class="hero-text">
        <h1>Student Assignment Helper</h1>
        <p>Turn an assignment sheet into clear requirements, a checklist, and a place to start.</p>
        <p class="note">For college students who want to understand an assignment quickly.</p>
        <div class="hero-buttons">
          <a class="button" href="/start">Start with your file</a>
          <a class="button button-outline" href="#how">See how it works</a>
        </div>
      </div>
      <img class="hero" src="/assignment-helper.png" alt="An assignment sheet turning into a checklist with two items checked off">
    </section>

    <h2 class="section-title">Three questions it is built for</h2>
    <div class="features">
      <div class="card feature">
        <h3>Main requirements</h3>
        <p>&ldquo;What are the main requirements of this assignment?&rdquo; Get the must-dos from your sheet in plain sentences.</p>
      </div>
      <div class="card feature">
        <h3>A checklist</h3>
        <p>&ldquo;Can you make a checklist of everything I need to complete?&rdquo; Turn long instructions into short items.</p>
      </div>
      <div class="card feature">
        <h3>Where to start</h3>
        <p>&ldquo;Which parts should I focus on first?&rdquo; Get a suggested order. It is a suggestion, so compare it with your due dates.</p>
      </div>
    </div>

    <div class="card" id="how">
      <h2 class="section-title">How it works</h2>
      <div class="steps">
        <div class="step"><span class="num">1</span><br><strong>Upload</strong><br>Your assignment sheet, class notes, or a screenshot of your course page: PDF, Word, text, or a picture.</div>
        <div class="step"><span class="num">2</span><br><strong>Ask</strong><br>One question, in plain words.</div>
        <div class="step"><span class="num">3</span><br><strong>Check</strong><br>Read the answer, then find it in your file before you rely on it.</div>
      </div>
      <a class="button" href="/start">Start</a>
    </div>

    <div class="card limits">
      <h2 class="section-title">Good to know</h2>
      <ul>
        <li>It reads only the files you upload with your question. It does not see your course page, your grades, or anything else.</li>
        <li>Answers can be wrong or leave things out. Always check them against your file.</li>
        <li>A scanned PDF holds no text. Upload a screenshot of the page instead.</li>
      </ul>
    </div>

    <p class="note"><strong>Privacy &amp; limits.</strong> Do not upload anything private: no real names, emails, phone numbers, student IDs, passwords, grades, or financial or medical information. Use fictional or public school files only. When you click Ask, your file and your question are sent to GPT-5.4 through BearcatGPT to get the answer. Answers can be wrong or leave things out, so check every answer against your file before you rely on it.</p>
    <footer class="note footer">Student Assignment Helper &middot; IT2025C final project &middot; Always check an answer against your own file.</footer>
  </body>
</html>"""

# The form. The button changes while the model reads your files.
INDEX_PAGE = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Ask a Question - Student Assignment Helper</title>
    <style>""" + STYLE + """</style>
  </head>
  <body>
    <nav class="nav"><a href="/">Home</a><a href="/start">Ask a question</a><a href="/about">About</a></nav>
    <header class="header">
      <h1>Student Assignment Helper</h1>
      <p>Upload your assignment sheet, notes, or a screenshot, and ask one question about it.</p>
    </header>
    <form class="card" action="/ask" method="post" enctype="multipart/form-data"
          onsubmit="this.querySelector('button').textContent = 'Reading your files...';">
      <label for="file">Your files: one or more (.txt, .csv, .md, .pdf, .docx, or a picture: .png, .jpg)</label>
      <input type="file" id="file" name="file" accept=".txt,.csv,.md,.pdf,.docx,.png,.jpg,.jpeg" multiple>
      <label for="prompt">Your question</label>
      <textarea id="prompt" name="prompt" rows="3">What are the main requirements of this assignment?</textarea>
      <button type="submit">Ask</button>
    </form>
    <p class="note">Use fictional or public school files only. Never upload passwords, student ID numbers, or financial or medical information.</p>
  </body>
</html>"""

# The answer page. {{ name }} prints a value from Python.
RESULT_PAGE = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Answer - Student Assignment Helper</title>
    <style>""" + STYLE + """</style>
  </head>
  <body>
    <nav class="nav"><a href="/">Home</a><a href="/start">Ask a question</a><a href="/about">About</a></nav>
    <header class="header">
      <h1>Answer</h1>
      <p><strong>Files:</strong> {{ files|join(", ") }} &middot; <strong>Question:</strong> {{ prompt }}</p>
    </header>
    <div class="card answer">{{ answer }}</div>
    <a class="button" href="/start">Ask another question</a>
  </body>
</html>"""

# The About page (Lab 12 bonus): what the app is, what it uses, and what it cannot do.
ABOUT_PAGE = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>About - Student Assignment Helper</title>
    <style>""" + STYLE + """</style>
  </head>
  <body>
    <nav class="nav"><a href="/">Home</a><a href="/start">Ask a question</a><a href="/about">About</a></nav>
    <header class="header">
      <h1>About the Student Assignment Helper</h1>
      <p>A class project for IT2025C that helps college students understand their assignments.</p>
    </header>
    <div class="card">
      <h2>What it is</h2>
      <p>You upload an assignment sheet, class notes, or a screenshot, and ask one question. The app sends your file and your question to GPT-5.4 and shows the answer.</p>
      <h2>What it uses</h2>
      <p>A small Flask app in Python. It reads .txt, .csv, .md, .pdf, and .docx files, plus .png and .jpg pictures, and it runs online on Vercel.</p>
      <h2>What it cannot do</h2>
      <ul>
        <li>It only knows what is in the files you upload with that question. It does not remember earlier questions or files.</li>
        <li>It cannot see your course page, grades, or due dates that are not in your file.</li>
        <li>Its answers can be wrong or leave things out, so check every answer against your file.</li>
        <li>It cannot read a scanned PDF (no text inside), and an upload over 4.5 MB is too large for the live app.</li>
      </ul>
    </div>
    <p class="note">Use fictional or public school files only. Never upload passwords, student ID numbers, or financial or medical information.</p>
  </body>
</html>"""

# ---------- 6. Pictures and scans: Week 7 and Week 5, in your app ----------
def sort_uploads(uploads):
    """Text from each file (Week 9), each picture as a picture part (Week 7), and the name of a file with no text (Week 5)."""
    file_texts, pictures = [], []
    for upload in uploads:
        name, data = upload.filename, upload.read()
        if name.lower().endswith((".png", ".jpg", ".jpeg")):      # a picture goes to the model as a picture
            import base64
            kind = "png" if name.lower().endswith(".png") else "jpeg"
            image_text = base64.b64encode(data).decode("utf-8")                                     # Week 7, line 13
            pictures.append({"type": "image_url", "image_url": {"url": "data:image/" + kind + ";base64," + image_text}})   # Week 7, line 30
        else:
            text = read_any(name, data)                               # bytes -> text (Week 9)
            if text.strip() == "":                                    # a scan: it looks like words, but holds no letters
                return file_texts, pictures, name
            file_texts.append((name, text))
    return file_texts, pictures, ""


if __name__ == "__main__":
    app.run(debug=True, port=5001)   # 5001, not 5000: on a Mac, AirPlay already uses 5000