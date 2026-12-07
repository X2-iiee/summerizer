import re
import streamlit as st
from groq import Groq
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import TranscriptsDisabled, NoTranscriptFound

# Page configuration
st.set_page_config(page_title="YouTube AI Summarizer", page_icon="🎥", layout="centered")

st.title("🎥 YouTube AI Summarizer")
st.write("Paste a YouTube link to get a clean summary and ask follow-up questions.")

# Sidebar Configuration
with st.sidebar:
    st.header("⚙️ Configuration")
    api_key = st.text_input(
        "Enter your Groq API Key",
        type="password",
        placeholder="gsk_...",
        help="Get a free API key at https://console.groq.com/keys",
    )
    model_choice = st.selectbox(
        "Select Free Model",
        options=[
            "openai/gpt-oss-20b",
            "openai/gpt-oss-120b",
            "qwen/qwen3.8-27b",
        ],
        index=0,
    )
    st.caption("Your API key is only used during your active session and is never saved.")

# Initialize session state variables
if "transcript" not in st.session_state:
    st.session_state.transcript = ""
if "summary" not in st.session_state:
    st.session_state.summary = ""
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "video_id" not in st.session_state:
    st.session_state.video_id = ""


def extract_video_id(url: str) -> str | None:
    """Extracts the 11-character YouTube video ID from standard, short, or embed URLs."""
    pattern = r"(?:v=|\/|youtu\.be\/|embed\/|shorts\/)([0-9A-Za-z_-]{11})"
    match = re.search(pattern, url)
    return match.group(1) if match else None


def fetch_transcript(video_id: str) -> str:
    """Fetches the English transcript text using youtube-transcript-api."""
    ytt_api = YouTubeTranscriptApi()
    fetched = ytt_api.fetch(video_id, languages=["en", "en-US", "en-GB"])
    return " ".join(snippet.text for snippet in fetched)


def generate_summary(client: Groq, transcript: str, model: str) -> str:
    """Generates a structured Overview, Key Points, and Conclusion."""
    # Trim very long transcripts (~24,000 chars) to stay safely inside free-tier token-per-minute limits
    trimmed_transcript = transcript[:24000]

    prompt = f"""
    Summarize the following YouTube video transcript clearly and concisely.
    Format your response using these exact three Markdown sections:

    ### 📌 Overview
    A short 2-3 sentence summary explaining what the video is about.

    ### 🔑 Key Points
    - Bullet points covering the main ideas, insights, or steps discussed.

    ### 🏁 Conclusion
    A brief 1-2 sentence final takeaway.

    Transcript:
    {trimmed_transcript}
    """

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a helpful assistant that summarizes YouTube videos accurately."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.4,
    )
    return response.choices[0].message.content


def ask_followup(client: Groq, transcript: str, chat_history: list, question: str, model: str) -> str:
    """Answers follow-up questions grounded in the video transcript."""
    trimmed_transcript = transcript[:24000]

    messages = [
        {
            "role": "system",
            "content": (
                "You are a helpful assistant answering questions about a YouTube video. "
                "Base your answers strictly on the transcript below. If the video does not mention "
                "something, say so clearly.\n\n"
                f"Video Transcript:\n{trimmed_transcript}"
            ),
        }
    ]
    messages.extend(chat_history)
    messages.append({"role": "user", "content": question})

    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.5,
    )
    return response.choices[0].message.content


# Main Input Section
youtube_url = st.text_input("YouTube Video URL", placeholder="https://www.youtube.com/watch?v=...")

if st.button("Summarize Video ✨", type="primary", use_container_width=True):
    if not api_key.strip():
        st.error("Please enter your Groq API Key in the left sidebar first.")
    elif not youtube_url.strip():
        st.warning("Please paste a YouTube video link.")
    else:
        vid_id = extract_video_id(youtube_url.strip())
        if not vid_id:
            st.error("Invalid YouTube URL. Please check the link and try again.")
        else:
            with st.spinner("Fetching transcript and generating summary..."):
                try:
                    transcript_text = fetch_transcript(vid_id)
                    client = Groq(api_key=api_key.strip())
                    summary_text = generate_summary(client, transcript_text, model_choice)

                    # Save results and reset previous chat history for the new video
                    st.session_state.video_id = vid_id
                    st.session_state.transcript = transcript_text
                    st.session_state.summary = summary_text
                    st.session_state.chat_history = []
                except (TranscriptsDisabled, NoTranscriptFound):
                    st.error("Captions/subtitles are disabled or unavailable for this video.")
                except Exception as e:
                    st.error(f"Something went wrong: {e}")

# Display Video Preview, Summary & Follow-Up Chat
if st.session_state.summary:
    st.divider()
    st.video(f"https://www.youtube.com/watch?v={st.session_state.video_id}")
    st.markdown(st.session_state.summary)

    st.divider()
    st.subheader("💬 Ask Follow-up Questions")

    # Render previous Q&A messages
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Chat input for follow-up questions
    if user_question := st.chat_input("Ask anything about this video..."):
        if not api_key.strip():
            st.error("Please enter your Groq API Key in the sidebar.")
        else:
            st.session_state.chat_history.append({"role": "user", "content": user_question})
            with st.chat_message("user"):
                st.markdown(user_question)

            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    try:
                        client = Groq(api_key=api_key.strip())
                        reply = ask_followup(
                            client,
                            st.session_state.transcript,
                            st.session_state.chat_history[:-1],
                            user_question,
                            model_choice,
                        )
                        st.markdown(reply)
                        st.session_state.chat_history.append({"role": "assistant", "content": reply})
                    except Exception as e:
                        st.error(f"Error answering question: {e}")