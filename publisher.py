import os
import json
import time
import urllib.parse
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
POSTS_PER_RUN = 2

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

def generate_hero_card_img(model):
    ctx_str = f"{model['context'] // 1000}K Context" if model['context'] < 1000000 else f"{model['context'] / 1000000:.1f}M Context"
    title_text = urllib.parse.quote(f"{model['name']}\n${model['in_price']}/1M In  |  ${model['out_price']}/1M Out\n{ctx_str}")
    img_url = f"https://placehold.co/1200x630/0A0A0A/FF6B00.png?text={title_text}&font=roboto"
    return f'<div style="margin-bottom:20px;"><img src="{img_url}" alt="{model["name"]} API Pricing & Token Cost" style="width:100%; height:auto; border-radius:10px; display:block;"/></div>'
def build_post_html(model, ai_data):
    safe_id = model["id"].replace("/", "_").replace("-", "_").replace(".", "_")
    in_p = model["in_price"]
    out_p = model["out_price"]
    ctx_k = f"{model['context']:,}"
    hero_card = generate_hero_card_img(model)

    html = f"""
{hero_card}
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
<!-- High-Converting B2B Affiliate CTA Box -->
<div style="background:linear-gradient(135deg, #0f172a 0%, #1e293b 100%); border:1px solid #334155; border-radius:10px; padding:18px 20px; margin:24px 0; color:#f8fafc;">
  <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:14px;">
    <div style="flex:1; min-width:240px;">
      <span style="background:#FF6B00; color:#fff; font-size:10px; font-weight:800; padding:3px 8px; border-radius:4px; text-transform:uppercase; letter-spacing:0.5px;">Infrastructure Optimization</span>
      <h4 style="margin:8px 0 4px 0 !important; font-size:16px; color:#ffffff;">Cut {model['name']} Inference Costs by up to 60%</h4>
      <p style="margin:0; font-size:13px; color:#cbd5e1; line-height:1.5;">Running high-volume production workloads? Deploy dedicated serverless GPU endpoints on RunPod with per-second billing and zero cold-start bottlenecks.</p>
    </div>
    <div style="display:flex; flex-direction:column; gap:8px; min-width:185px;">
  <a href="https://runpod.io?ref=r8kkhyia" target="_blank" rel="nofollow sponsored noopener" style="background:#FF6B00; color:#ffffff; text-align:center; padding:10px 14px; font-size:13px; font-weight:700; text-decoration:none; border-radius:6px;">Deploy on Cloud GPU →</a>
  <a href="https://try.elevenlabs.io/rygkxw8fm9sj" target="_blank" rel="nofollow sponsored noopener" style="background:transparent; border:1px solid #64748b; color:#e2e8f0; text-align:center; padding:7px 12px; font-size:12px; font-weight:600; text-decoration:none; border-radius:6px;">Add Voice AI API (Free Tier)</a>
  <a href="https://cloud.vast.ai/?ref_id=882585" target="_blank" rel="nofollow sponsored noopener" style="background:transparent; border:1px solid #64748b; color:#e2e8f0; text-align:center; padding:8px 12px; font-size:12px; font-weight:600; text-decoration:none; border-radius:6px;">Rent Low-Cost GPU on Vast.ai</a>
  <a href="https://www.godedi.net" style="background:transparent; border:1px solid #64748b; color:#e2e8f0; text-align:center; padding:7px 12px; font-size:12px; font-weight:600; text-decoration:none; border-radius:6px;">Compare All Model Rates</a>
    </div>
  </div>
</div>
<!-- Embedded Interactive Model Cost Calculator -->
<div style="background:#ffffff; border:1px solid #cbd5e1; border-radius:10px; padding:20px; margin:28px 0; box-shadow:0 4px 6px -1px rgba(0,0,0,0.05);">
  <h3 style="margin-top:0 !important; font-size:18px; color:#0f172a;">Interactive {model['name']} Monthly Cost Estimator</h3>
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
