import re
import requests
import streamlit as st
import pandas as pd
import psutil
import time

# --- UI Styling Configuration ---
st.set_page_config(page_title="PikPak Max Harvester", page_icon="🔗", layout="wide")

st.markdown("""
    <style>
    .main { background: linear-gradient(135deg, #f8fafc 0%, #ffffff 100%); font-family: 'Inter', sans-serif; }
    h1 { color: #0f172a; font-weight: 800; letter-spacing: -1.5px; }
    .stButton>button {
        background: linear-gradient(135deg, #bc84ee 0%, #8b5cf6 100%);
        color: white; border: none; padding: 0.75rem 2.5rem; border-radius: 14px; font-weight: 700;
        box-shadow: 0 4px 10px rgba(139, 92, 246, 0.2); transition: all 0.3s ease;
    }
    .stButton>button:hover { transform: translateY(-2px); box-shadow: 0 12px 20px rgba(139, 92, 246, 0.4); }
    .stTextInput>div>div>input, .stNumberInput>div>div>input { border-radius: 12px; border: 1px solid #cbd5e1; padding: 12px; }
    [data-testid="stMetric"] { background: #ffffff; padding: 20px; border-radius: 16px; border: 1px solid #e2e8f0; }
    </style>
    """, unsafe_allow_html=True)

# --- Initialize Intelligent Session Memory ---
if "folder_data" not in st.session_state:
    st.session_state.folder_data = []         
    st.session_state.next_page_token = ""     
    st.session_state.has_more_pages = True    
    st.session_state.active_share_id = ""
    st.session_state.folder_password = ""
    st.session_state.is_locked = False

def extract_share_id(url):
    match = re.search(r'/s/([^/?]+)', url)
    return match.group(1) if match else url

def check_server_resources():
    return psutil.virtual_memory().percent < 85.0

# Dynamic Fetcher with Live Status Reporting Animation
def fetch_up_to_target(target_index, status_element):
    # Safety ceiling expanded to 10,000 items to support larger batch windows safely
    SAFETY_CEILING = 10000
    effective_target = min(target_index, SAFETY_CEILING)
    
    if len(st.session_state.folder_data) >= effective_target or not st.session_state.has_more_pages:
        status_element.write("✨ Requested items already available in local cache memory!")
        return True, None

    api_url = "https://api-drive.mypikpak.com/drive/v1/share/list"
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    try:
        page_count = 1
        while len(st.session_state.folder_data) < effective_target and st.session_state.has_more_pages:
            status_element.write(f"📥 Connecting to PikPak servers... Downloading directory batch #{page_count}")
            
            payload = {
                "share_id": st.session_state.active_share_id,
                "limit": 200,
                "next_page_token": st.session_state.next_page_token
            }
            if st.session_state.folder_password:
                payload["pass_code"] = st.session_state.folder_password
                
            response = requests.post(api_url, json=payload, headers=headers)
            if response.status_code != 200:
                return False, "Communication glitch with backend database. Please check your connection."
                
            data = response.json()
            files = data.get("files", [])
            if not files:
                st.session_state.has_more_pages = False
                break
                
            st.session_state.folder_data.extend(files)
            st.session_state.next_page_token = data.get("next_page_token", "")
            
            status_element.write(f"📋 Successfully indexed {len(st.session_state.folder_data)} links so far...")
            page_count += 1
            time.sleep(0.2)  # Subtle pacing to give smooth visual feedback to the user
            
            if not st.session_state.next_page_token or len(st.session_state.folder_data) >= SAFETY_CEILING:
                st.session_state.has_more_pages = False
                break
                
        return True, None
    except Exception as e:
        return False, f"Network exception: {e}"

# --- Layout Grid ---
col1, col2 = st.columns([2.2, 1])

with col1:
    st.title("🚀 PikPak Adaptive Range Harvester")
    st.write("Engineered with lazy-loading chunk architecture to handle tiny folders or massive directories safely.")
    
    # PHASE 1: Awaiting Link Input
    if not st.session_state.is_locked:
        with st.container(border=True):
            st.markdown("### 📥 Step 1: Initialize Folder Connection")
            input_url = st.text_input("Paste PikPak Share Link:", placeholder="https://mypikpak.com/s/...")
            input_pass = st.text_input("Folder Password (Leave blank if none):", type="password")
            
            if st.button("Connect & Initialize Map", use_container_width=True):
                if not input_url:
                    st.error("Please insert a valid target link.")
                else:
                    st.session_state.active_share_id = extract_share_id(input_url)
                    st.session_state.folder_password = input_pass.strip()
                    st.session_state.folder_data = []
                    st.session_state.next_page_token = ""
                    st.session_state.has_more_pages = True
                    
                    # Run verification connection
                    with st.status("🔌 Creating handshake with directory source...", expanded=True) as setup_status:
                        success, err = fetch_up_to_target(1, setup_status)
                        if not success or not st.session_state.folder_data:
                            st.error(err or "Link initialization failed. Double-check link validity or password requirements.")
                        else:
                            setup_status.update(label="✅ Connection Locked!", state="complete", expanded=False)
                            st.session_state.is_locked = True
                            st.rerun()

    # PHASE 2: Connection Established -> Slicing Enabled
    else:
        current_loaded_count = len(st.session_state.folder_data)
        status_text = f"🔒 Link Active. Currently mapped: {current_loaded_count} items."
        if st.session_state.has_more_pages:
            status_text += " (More items available deeper in directory)"
        else:
            status_text += " (Entire folder fully mapped)"
            
        st.success(status_text)
        
        if st.button("🔄 Disconnect & Process Alternative Link", type="secondary"):
            st.session_state.folder_data = []
            st.session_state.next_page_token = ""
            st.session_state.has_more_pages = True
            st.session_state.is_locked = False
            st.rerun()
            
        with st.container(border=True):
            st.markdown("### 🔢 Step 2: Extract Sliced Range Block")
            st.write("Enter the index block you require. (Maximum export batch allowed: 1,000 items)")
            
            range_col1, range_col2 = st.columns(2)
            with range_col1:
                from_input = st.number_input("From Item #", min_value=1, value=1, step=1)
            with range_col2:
                to_input = st.number_input("To Item #", min_value=1, value=50, step=1)
                
            if st.button("⚡ Extract Custom Range Block", use_container_width=True):
                if from_input > to_input:
                    st.error("Start boundary value cannot exceed terminal boundary value.")
                elif (to_input - from_input + 1) > 1000:
                    st.error("Safety constraint violated: Single batch extraction size cannot exceed 1,000 links.")
                elif not check_server_resources():
                    st.error("Server safety guard triggered. Resources heavily utilized. Re-try in a minute.")
                else:
                    # ENGAGING ANIMATION LAYER: Starts the live progress dashboard console
                    with st.status("🛠️ Slicing directory matrices...", expanded=True) as live_status:
                        live_status.write("🔍 Parsing internal memory registries...")
                        
                        # Dynamically fetches data pages if needed
                        success, err = fetch_up_to_target(to_input, live_status)
                        
                        if not success:
                            st.error(err)
                        else:
                            total_available = len(st.session_state.folder_data)
                            start_idx = from_input - 1
                            end_idx = min(total_available, to_input)
                            
                            sliced_items = st.session_state.folder_data[start_idx:end_idx]
                            extracted_count = len(sliced_items)
                            
                            if extracted_count == 0:
                                st.error(f"Selected range is out of bounds! Server has only mapped up to {total_available} files for this directory.")
                            else:
                                live_status.write("⚡ Assembling download packages and finalizing document rows...")
                                
                                # Compile output elements
                                text_output = f"--- EXTRACTED BATCH RANGE ({from_input} to {from_input + extracted_count - 1}) ---\n\n"
                                preview_names = []
                                preview_links = []
                                
                                current_serial = from_input
                                for f in sliced_items:
                                    name = f.get('name')
                                    url = f.get('links', {}).get('application/octet-stream', {}).get('url') or f.get('web_content_link') or f"https://mypikpak.com/s/{st.session_state.active_share_id}/{f.get('id')}"
                                    
                                    text_output += f"{current_serial}. File: {name}\nURL: {url}\n\n"
                                    preview_names.append(name)
                                    preview_links.append(url)
                                    current_serial += 1
                                    
                                # Close the progress panel with a beautiful success state
                                live_status.update(label="🎉 Text file generated successfully!", state="complete", expanded=False)
                                
                                # Print Layout Metrics
                                st.write("### 📊 Batch Metrics")
                                c1, c2 = st.columns(2)
                                c1.metric("Current Memory Map Size", f"{total_available} items")
                                c2.metric("Extracted Output Count", f"{extracted_count} links")
                                
                                # Render Table Preview Component
                                preview_df = pd.DataFrame({
                                    "No.": range(from_input, from_input + extracted_count),
                                    "File Name": preview_names,
                                    "Download URL": preview_links
                                })
                                st.dataframe(preview_df, use_container_width=True, hide_index=True)
                                
                                st.download_button(
                                    label=f"📥 Download Items {from_input} to {from_input + extracted_count - 1} (.txt)",
                                    data=text_output,
                                    file_name=f"pikpak_slice_{from_input}_to_{from_input + extracted_count - 1}.txt",
                                    use_container_width=True
                                )

with col2:
    st.header("Server Status")
    ram = psutil.virtual_memory().percent
    st.metric("Core Memory Load", f"{ram}%", delta="- Stable" if ram < 80 else "+ Heavy")
    if ram > 85:
        st.warning("⚠️ High server load precautions active.")
    else:
        st.success("🟢 Operating matrix completely green.")
