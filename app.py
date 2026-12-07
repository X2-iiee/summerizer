import streamlit as st
from groq import Groq

# Page configuration
st.set_page_config(page_title="YouTube AI Summarizer", page_icon="🎥", layout="centered")

st.title("🎥 YouTube AI Summarizer")
st.write("Summarize any YouTube video and ask follow-up questions using only your Groq API key.")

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
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "openai/gpt-oss-20b",
        ],
        index=0,
    )
    st.caption("Your API key is only used during this session and is never saved.")

# Initialize session state variables
if "transcript" not in st.session_state:
    st.session_state.transcript = ""
if "summary" not in st.session_state:
    st.session_state.summary = ""
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "video_url" not in st.session_state:
    st.session_state.video_url = ""


def generate_summary(client: Groq, transcript: str, model: str) -> str:
    """Generates a structured Overview, Key Points, and Conclusion."""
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


# Main Input Area
youtube_url = st.text_input(
    "YouTube Video Link (Optional — for video preview)",
    placeholder="https://www.youtube.com/watch?v=...",
)

st.info(
    "**How to get the transcript in 5 seconds:** Open the YouTube video → click **'...more'** in the description → "
    "click **'Show transcript'** → copy the text and paste it below."
)

transcript_input = st.text_area(
    "Paste Video Transcript",
    height=200,
    placeholder="Paste the YouTube transcript here...",
)

if st.button("Summarize Video ✨", type="primary", use_container_width=True):
    if not api_key.strip():
        st.error("Please enter your Groq API Key in the left sidebar first.")
    elif not transcript_input.strip():
        st.warning("Please paste the video transcript in the box above.")
    else:
        with st.spinner("Generating summary with Groq..."):
            try:
                client = Groq(api_key=api_key.strip())
                summary_text = generate_summary(client, transcript_input.strip(), model_choice)

                st.session_state.video_url = youtube_url.strip()
                st.session_state.transcript = transcript_input.strip()
                st.session_state.summary = summary_text
                st.session_state.chat_history = []
            except Exception as e:
                st.error(f"Groq API Error: {e}")

# Display Video Preview, Summary & Follow-Up Chat
if st.session_state.summary:
    st.divider()
    if st.session_state.video_url:
        st.video(st.session_state.video_url)
    st.markdown(st.session_state.summary)

    st.divider()
    st.subheader("💬 Ask Follow-up Questions")

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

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
