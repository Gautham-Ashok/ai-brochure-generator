import streamlit as st
import os
import json
from dotenv import load_dotenv
from openai import OpenAI

from scraper import fetch_website_contents, fetch_website_links

# 1. Page Setup
st.set_page_config(page_title="AI Brochure Generator", page_icon="🚀", layout="wide")
st.title("🚀 AI Company Brochure Generator")
st.markdown("Enter a company URL below, and I will scrape their site, find relevant pages, and generate a brochure for you.")

# 2. Sidebar for API Key & Settings
with st.sidebar:
    st.header("Settings")
    # Try to load from .env first, otherwise ask user
    load_dotenv(override=True)
    api_key = os.getenv('OPENAI_API_KEY')
    
    if not api_key:
        api_key = st.text_input("Enter OpenAI API Key", type="password")
    
    model_name = st.selectbox("Select Model", ["gemini-2.5-flash", "gpt-4o", "gpt-4o-mini"], index=0)
    
    st.divider()
    st.markdown("Designed by **Gautham**")

# 3. Prompts (Moved here for cleanliness)
link_system_prompt = """
You are provided with a list of links found on a webpage.
You are able to decide which of the links would be most relevant to include in a brochure about the company,
such as links to an About page, or a Company page, or Careers/Jobs pages.
Respond in JSON as in this example:
{
    "links": [
        {"type": "about page", "url": "https://full.url/goes/here/about"},
        {"type": "careers page", "url": "https://another.full.url/careers"}
    ]
}
"""

brochure_system_prompt = """
You are an assistant that analyzes the contents of several relevant pages from a company website
and creates a short brochure about the company for prospective customers, investors and recruits.
Respond in markdown without code blocks.
Include details of company culture, customers and careers/jobs if you have the information.
"""

# 4. Define Functions (Adapted from your Notebook)
def get_links_user_prompt(url):
    links = fetch_website_links(url)
    user_prompt = f"Here is the list of links on the website {url} -\nPlease decide which of these are relevant web links for a brochure about the company, respond with the full https URL in JSON format.\nDo not include Terms of Service, Privacy, email links.\nLinks:\n"
    user_prompt += "\n".join(links)
    return user_prompt

def get_brochure_user_prompt(company_name, url, all_contents):
    user_prompt = f"You are looking at a company called: {company_name}\nHere are the contents of its landing page and other relevant pages;\nuse this information to build a short brochure of the company in markdown without code blocks.\n\n"
    user_prompt += all_contents
    user_prompt = user_prompt[:10_000] # Increased limit slightly
    return user_prompt

# 5. The Main App Interface
col1, col2 = st.columns(2)
with col1:
    company_name = st.text_input("Company Name", placeholder="e.g., Hugging Face")
with col2:
    url = st.text_input("Company URL", placeholder="https://huggingface.co")

if st.button("Generate Brochure", type="primary"):
    if not api_key:
        st.error("Please provide an API Key in the sidebar or .env file.")
    elif not url or not company_name:
        st.error("Please fill in both Company Name and URL.")
    else:
        # Initialize Client
        client = OpenAI(api_key=api_key, base_url="https://generativelanguage.googleapis.com/v1beta/" if "gemini" in model_name else None)
        
        # --- PHASE 1: FIND LINKS ---
        with st.status("Phase 1: Scouting Website...", expanded=True) as status:
            st.write("🔍 Fetching landing page links...")
            
            # Call AI to filter links
            try:
                response = client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": link_system_prompt},
                        {"role": "user", "content": get_links_user_prompt(url)}
                    ],
                    response_format={'type': 'json_object'}
                )
                links_data = json.loads(response.choices[0].message.content)
                relevant_links = links_data.get('links', [])
                
                st.write(f"✅ Found {len(relevant_links)} relevant pages:")
                for link in relevant_links:
                    st.write(f"- {link['type']} ({link['url']})")
                
                status.update(label="Phase 1 Complete!", state="complete", expanded=False)
            except Exception as e:
                st.error(f"Error finding links: {e}")
                st.stop()

        # --- PHASE 2: SCRAPE CONTENT ---
        with st.status("Phase 2: Reading Content...", expanded=True) as status:
            all_contents = f"## Landing Page:\n{fetch_website_contents(url)}\n"
            
            progress_bar = st.progress(0)
            for i, link in enumerate(relevant_links):
                st.write(f"📄 Reading: {link['type']}...")
                page_content = fetch_website_contents(link["url"])
                all_contents += f"\n\n### Link: {link['type']}\n{page_content}"
                progress_bar.progress((i + 1) / len(relevant_links))
            
            status.update(label="Phase 2 Complete!", state="complete", expanded=False)

        # --- PHASE 3: GENERATE BROCHURE ---
        st.subheader("📝 Generated Brochure")
        
        # Stream the output directly to the screen
        stream = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": brochure_system_prompt},
                {"role": "user", "content": get_brochure_user_prompt(company_name, url, all_contents)}
            ],
            stream=True
        )
        st.write_stream(stream)