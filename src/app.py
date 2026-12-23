import streamlit as st
from agent.loop import run_agent


st.set_page_config(
    page_title="AI Agent Support",
    page_icon="🎓",
    layout="centered"
)

st.title("🎓 Поддержка онлайн-школы")


if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.header("Управление")

    if st.button("➕ Новый диалог"):
        st.session_state.messages = []
        st.session_state.history = []
        st.rerun()

if "history" not in st.session_state:
    st.session_state.history = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Введите сообщение..."):

    st.session_state.messages.append({
        "role": "user",
        "content": prompt
    })

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Думаю..."):

            response = run_agent(
                user_message=prompt,
                history=st.session_state.history
            )

        st.markdown(response)

    st.session_state.messages.append({
        "role": "assistant",
        "content": response
    })