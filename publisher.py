import os
import json
import time
import requests
from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

# Konfigurasi Environment
BLOG_ID = os.environ["BLOG_ID"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
CLIENT_ID = os.environ["BLOGGER_CLIENT_ID"]
CLIENT_SECRET = os.environ["BLOGGER_CLIENT_SECRET"]
REFRESH_TOKEN = os.environ["BLOGGER_REFRESH_TOKEN"]
POSTS_PER_RUN = 2  # Terbitkan 2 halaman presisi per hari (aman untuk AdSense)

HISTORY_FILE = "posted_models.json"

def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r") as f:
            return json.load(f)
    return []

def save_history(history):
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)

def fetch_openrouter_models():
    url = "https://openrouter.ai/api/v1/models"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    data = resp.json().get("data", [])
    
    valid_models = []
    for m in data:
        pricing = m.get("pricing", {})
        try:
            in_price = float(pricing.get("prompt", 0)) * 1_000_000
            out_price = float(pricing.get("completion", 0)) * 1_000_000
        except (ValueError, TypeError):
            continue
        # Filter hanya model berbayar aktif dengan konteks >= 8k
        if in_price > 0 and out_price > 0 and m.get("context_length", 0) >= 8192:
            valid_models.append({
                "id": m["id"],
                "name": m.get("name", m["id"]),
                "context": m.get("context_length", 0),
                "in_price": round(in_price, 4),
                "out_price": round(out_price, 4),
                "description": m.get("description", "")
            })
    return valid_models

def generate_technical_analysis(model):
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = f"""
You are a principal AI infrastructure engineer writing for GodediLabs (an enterprise LLM pricing and hardware benchmark publication).
Write a crisp, high-signal technical breakdown for the model: {model['name']} (ID: {model['id']}).
Specifications:
- Context Window: {model['context']:,} tokens
- Input API Price: ${model['in_price']} per 1M tokens
- Output API Price: ${model['out_price']} per 1M tokens
- Raw Notes: {model['description']}

STRICT RULES:
1. Return ONLY valid JSON with keys: "summary_fact", "architecture_analysis", "use_cases_html", "faq_q1", "faq_a1", "faq_q2", "faq_a2".
2. "summary_fact" MUST be a 2-sentence zero-fluff factual answer block stating exact input/output pricing per 1M tokens and context window (optimized for Google AI Overviews).
3. "architecture_analysis" MUST be 2 concise, authoritative HTML <p> paragraphs evaluating token economics, latency trade-offs, and comparison against GPT-4o ($2.50/$10.00) or Claude 3.7 Sonnet ($3.00/$15.00).
4. "use_cases_html" MUST be an HTML <ul> list with 3 concrete production scenarios (e.g., RAG, agentic extraction, code synthesis).
5. BANNED WORDS: delve, tapestry, ever-evolving, landscape, game-changer, unlock, unleash, realm, testament, in conclusion. Write like a senior systems architect.
"""
    response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt,
    config={"response_mime_type": "application/json"}
)
    return json.loads(response.text)
import urllib.parse

def generate_hero_card_img(model):
    # Membuat gambar SVG kartu teknis beresolusi tinggi (1200x630) via Data URI
    provider = model["id"].split("/")[0].upper()
    name_clean = model["name"][:34]
    ctx_k = f"{model['context'] // 1000}K" if model['context'] < 1000000 else f"{model['context'] / 1000000:.1f}M"
    
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
      <rect width="1200" height="630" fill="#0A0A0A"/>
      <rect x="40" y="40" width="1120" height="550" rx="16" fill="#111827" stroke="#1F2937" stroke-width="2"/>
      <rect x="80" y="85" width="180" height="36" rx="6" fill="#FF6B00"/>
      <text x="170" y="109" font-family="Arial, sans-serif" font-size="16" font-weight="bold" fill="#FFFFFF" text-anchor="middle">{provider}</text>
      <text x="1120" y="110" font-family="Arial, sans-serif" font-size="18" font-weight="bold" fill="#9CA3AF" text-anchor="end">GODEDILABS BENCHMARK</text>
      <text x="80" y="210" font-family="Arial, sans-serif" font-size="46" font-weight="bold" fill="#FFFFFF">{name_clean}</text>
      <text x="80" y="260" font-family="Arial, sans-serif" font-size="22" fill="#94A3B8">API Pricing, Token Economics & Inference Cost Matrix</text>
      <line x1="80" y1="310" x2="1120" y2="310" stroke="#1E293B" stroke-width="2"/>
      <rect x="80" y="350" width="320" height="170" rx="12" fill="#0F172A" stroke="#334155"/>
      <text x="110" y="395" font-family="Arial, sans-serif" font-size="16" fill="#94A3B8">INPUT / 1M TOKENS</text>
      <text x="110" y="465" font-family="Arial, sans-serif" font-size="48" font-weight="bold" fill="#38BDF8">${model['in_price']}</text>
      <rect x="440" y="350" width="320" height="170" rx="12" fill="#0F172A" stroke="#334155"/>
      <text x="470" y="395" font-family="Arial, sans-serif" font-size="16" fill="#94A3B8">OUTPUT / 1M TOKENS</text>
      <text x="470" y="465" font-family="Arial, sans-serif" font-size="48" font-weight="bold" fill="#4ADE80">${model['out_price']}</text>
      <rect x="800" y="350" width="320" height="170" rx="12" fill="#0F172A" stroke="#334155"/>
      <text x="830" y="395" font-family="Arial, sans-serif" font-size="16" fill="#94A3B8">CONTEXT WINDOW</text>
      <text x="830" y="465" font-family="Arial, sans-serif" font-size="48" font-weight="bold" fill="#F8FAFC">{ctx_k}</text>
    </svg>"""
    encoded = urllib.parse.quote(svg)
    return f'<div style="margin-bottom:20px;"><img src="data:image/svg+xml;utf8,{encoded}" alt="{model["name"]} API Pricing Card" style="width:100%; height:auto; border-radius:10px; display:block;"/></div>'
def build_post_html(model, ai_data):
    safe_id = model["id"].replace("/", "_").replace("-", "_").replace(".", "_")
    in_p = model["in_price"]
    out_p = model["out_price"]
    ctx_k = f"{model['context']:,}"

    html = f"""
    def build_post_html(model, ai_data):
    safe_id = model["id"].replace("/", "_").replace("-", "_").replace(".", "_")
    in_p = model["in_price"]
    out_p = model["out_price"]
    ctx_k = f"{model['context']:,}"
    hero_card = generate_hero_card_img(model)

    html = f"""
{hero_card}
<!-- Zero-Fluff Answer Block for Google AI Overviews -->
<!-- Zero-Fluff Answer Block for Google AI Overviews -->
<div style="background:#f8fafc; border-left:4px solid #FF6B00; padding:16px 20px; margin-bottom:24px; font-size:15px; color:#0f172a;">
  <strong>Executive Pricing Summary:</strong> {ai_data['summary_fact']}
</div>

<h2>Technical Specifications & Token Rates</h2>
<table style="width:100%; border-collapse:collapse; margin:16px 0; font-size:14px;">
  <thead>
    <tr style="background:#0A0A0A; color:#ffffff;">
      <th style="padding:10px; text-align:left;">Parameter</th>
      <th style="padding:10px; text-align:left;">Specification</th>
    </tr>
  </thead>
  <tbody>
    <tr style="border-bottom:1px solid #e2e8f0;">
      <td style="padding:10px; font-weight:600;">Model Identifier</td>
      <td style="padding:10px;"><code>{model['id']}</code></td>
    </tr>
    <tr style="border-bottom:1px solid #e2e8f0; background:#f8fafc;">
      <td style="padding:10px; font-weight:600;">Max Context Window</td>
      <td style="padding:10px;">{ctx_k} tokens</td>
    </tr>
    <tr style="border-bottom:1px solid #e2e8f0;">
      <td style="padding:10px; font-weight:600;">Input Token Cost</td>
      <td style="padding:10px;"><strong>${in_p}</strong> / 1M tokens</td>
    </tr>
    <tr style="border-bottom:1px solid #e2e8f0; background:#f8fafc;">
      <td style="padding:10px; font-weight:600;">Output Token Cost</td>
      <td style="padding:10px;"><strong>${out_p}</strong> / 1M tokens</td>
    </tr>
  </tbody>
</table>

<!-- Embedded Interactive Model Cost Calculator -->
<div style="background:#ffffff; border:1px solid #cbd5e1; border-radius:10px; padding:20px; margin:28px 0; box-shadow:0 4px 6px -1px rgba(0,0,0,0.05);">
  <h3 style="margin-top:0; font-size:18px; color:#0f172a;">Interactive {model['name']} Monthly Cost Estimator</h3>
  <p style="font-size:13px; color:#475569; margin-bottom:14px;">Adjust your expected daily request volume to calculate exact API spend for this model:</p>
  <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(160px, 1fr)); gap:12px; margin-bottom:16px;">
    <div>
      <label style="display:block; font-size:12px; font-weight:600; color:#334155;">Input Tokens / Call</label>
      <input id="in_{safe_id}" type="number" value="1500" min="10" style="width:100%; padding:8px; border:1px solid #cbd5e1; border-radius:6px;">
    </div>
    <div>
      <label style="display:block; font-size:12px; font-weight:600; color:#334155;">Output Tokens / Call</label>
      <input id="out_{safe_id}" type="number" value="500" min="10" style="width:100%; padding:8px; border:1px solid #cbd5e1; border-radius:6px;">
    </div>
    <div>
      <label style="display:block; font-size:12px; font-weight:600; color:#334155;">Requests / Day</label>
      <input id="req_{safe_id}" type="number" value="1000" min="1" style="width:100%; padding:8px; border:1px solid #cbd5e1; border-radius:6px;">
    </div>
  </div>
  <div style="background:#0f172a; color:#ffffff; padding:14px 18px; border-radius:8px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
    <div>
      <div style="font-size:11px; color:#94a3b8; text-transform:uppercase;">Estimated Monthly Cost (30 Days)</div>
      <div id="res_{safe_id}" style="font-size:26px; font-weight:800; color:#38bdf8;">$0.00</div>
    </div>
    <a href="/p/llm-api-cost-token-calculator.html" style="background:#FF6B00; color:#ffffff; padding:8px 14px; font-size:12px; font-weight:700; text-decoration:none; border-radius:6px;">Compare All Models →</a>
  </div>
</div>
<script>
(function(){{
  const inEl = document.getElementById("in_{safe_id}");
  const outEl = document.getElementById("out_{safe_id}");
  const reqEl = document.getElementById("req_{safe_id}");
  const resEl = document.getElementById("res_{safe_id}");
  function calc(){{
    const i = parseFloat(inEl.value)||0;
    const o = parseFloat(outEl.value)||0;
    const r = parseFloat(reqEl.value)||0;
    const total = ((i * r * 30)/1e6)*{in_p} + ((o * r * 30)/1e6)*{out_p};
    resEl.textContent = "$" + total.toLocaleString("en-US", {{minimumFractionDigits:2, maximumFractionDigits:2}});
  }}
  [inEl, outEl, reqEl].forEach(el => el.addEventListener("input", calc));
  calc();
}})();
</script>

<h2>Economic & Latency Evaluation</h2>
{ai_data['architecture_analysis']}

<h2>Recommended Production Workloads</h2>
{ai_data['use_cases_html']}

<h2>Frequently Asked Questions</h2>
<h3>{ai_data['faq_q1']}</h3>
<p>{ai_data['faq_a1']}</p>
<h3>{ai_data['faq_q2']}</h3>
<p>{ai_data['faq_a2']}</p>

<script type="application/ld+json">
{{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {{
      "@type": "Question",
      "name": {json.dumps(ai_data['faq_q1'])},
      "acceptedAnswer": {{
        "@type": "Answer",
        "text": {json.dumps(ai_data['faq_a1'])}
      }}
    }},
    {{
      "@type": "Question",
      "name": {json.dumps(ai_data['faq_q2'])},
      "acceptedAnswer": {{
        "@type": "Answer",
        "text": {json.dumps(ai_data['faq_a2'])}
      }}
    }}
  ]
}}
</script>
"""
    return html

def get_blogger_service():
    creds = Credentials(
        token=None,
        refresh_token=REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        scopes=["https://www.googleapis.com/auth/blogger"]
    )
    return build("blogger", "v3", credentials=creds)

def main():
    history = load_history()
    models = fetch_openrouter_models()
    service = get_blogger_service()
    
    published_count = 0
    for m in models:
        if m["id"] in history:
            continue
        if published_count >= POSTS_PER_RUN:
            break
            
        print(f"Processing: {m['name']}...")
        try:
            ai_data = generate_technical_analysis(m)
            content_html = build_post_html(m, ai_data)
            title = f"{m['name']} API Pricing, Token Economics & Cost Calculator (2026)"
            
            body = {
                "kind": "blogger#post",
                "blog": {"id": BLOG_ID},
                "title": title,
                "content": content_html,
                "labels": ["AI-Applications", "Cloud-Hardware"]
            }
            service.posts().insert(blogId=BLOG_ID, body=body, isDraft=False).execute()
            history.append(m["id"])
            save_history(history)
            published_count += 1
            print(f"Published: {title}")
            time.sleep(10)
        except Exception as e:
            print(f"Error on {m['id']}: {e}")

if __name__ == "__main__":
    main()
