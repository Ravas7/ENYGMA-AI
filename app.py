import streamlit as st
import requests
import json
from supabase import create_client, Client

SUPABASE_URL = st.secrets["SUPABASE_URL"]
SUPABASE_KEY = st.secrets["SUPABASE_KEY"]
OPENROUTER_API_KEY = st.secrets["OPENROUTER_API_KEY"]

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

def avaliar_resposta_ia(pergunta, resposta_correta, resposta_usuario):
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }
    
    prompt = f"""
    Você é o juiz de um jogo de enigmas. Sua tarefa é avaliar se a resposta do usuário está correta semanticamente (aceite sinônimos e erros de digitação leves).
    Enigma: {pergunta}
    Resposta Correta Esperada: {resposta_correta}
    Resposta do Usuário: {resposta_usuario}
    
    Responda EXCLUSIVAMENTE com um JSON válido neste formato:
    {{"correta": true ou false, "feedback": "uma mensagem divertida explicando se ele acertou ou errou e o porquê"}}
    """
    
    data = {
        "model": "openai/gpt-3.5-turbo",
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"}
    }
    
    try:
        response = requests.post(url, headers=headers, json=data)
        resultado = response.json()['choices'][0]['message']['content']
        return json.loads(resultado)
    except Exception as e:
        return {"correta": False, "feedback": f"Erro de comunicação com a IA: {e}"}

PONTOS_INICIAIS = {"Fácil": 5000, "Médio": 10000, "Difícil": 15000}
PENALIDADE_ERRO = -1000
PENALIDADES_DICA = [0, -1000, -2000, -3000]

if 'pontuacao' not in st.session_state:
    st.session_state.pontuacao = 0
if 'dicas_usadas' not in st.session_state:
    st.session_state.dicas_usadas = 0
if 'enigma_atual_id' not in st.session_state:
    st.session_state.enigma_atual_id = 1
if 'acertou_fase' not in st.session_state:
    st.session_state.acertou_fase = False
if 'feedback_ia' not in st.session_state:
    st.session_state.feedback_ia = ""

st.title("Jogo de Enigmas com IA")

try:
    resposta_db = supabase.table("enigma").select("*").eq("id", st.session_state.enigma_atual_id).execute()
    
    if len(resposta_db.data) == 0:
        st.balloons()
        st.success(f"VITÓRIA! Você resolveu todos os enigmas e finalizou o jogo com {st.session_state.pontuacao} pontos!")
        if st.button("Jogar Novamente"):
            st.session_state.clear()
            st.rerun()
        st.stop()
        
    enigma_atual = resposta_db.data[0]
except Exception as e:
    st.error(f"Erro ao conectar com o banco: {e}")
    st.stop()

if st.session_state.pontuacao == 0 and st.session_state.dicas_usadas == 0 and st.session_state.enigma_atual_id == 1:
    st.session_state.pontuacao = PONTOS_INICIAIS[enigma_atual['nivel']]

st.write(f"Nível: {enigma_atual['nivel']} | Pontuação Total: {st.session_state.pontuacao}")
st.divider()

if st.session_state.acertou_fase:
    st.success(f"Acertou! {st.session_state.feedback_ia}")
    
    if st.button("Ir para o Próximo Enigma"):
        st.session_state.enigma_atual_id += 1
        st.session_state.dicas_usadas = 0
        st.session_state.acertou_fase = False
        
        proxima_fase_db = supabase.table("enigma").select("*").eq("id", st.session_state.enigma_atual_id).execute()
        if len(proxima_fase_db.data) > 0:
            st.session_state.pontuacao += PONTOS_INICIAIS[proxima_fase_db.data[0]['nivel']]
            
        st.rerun()

else:
    st.subheader(f"Enigma #{st.session_state.enigma_atual_id}:")
    st.info(enigma_atual['pergunta'])

    st.write("---")
    col_dica, col_espaco = st.columns([1, 3])
    with col_dica:
        if st.button(f"Pedir Dica ({st.session_state.dicas_usadas}/3)"):
            if st.session_state.dicas_usadas < 3:
                st.session_state.dicas_usadas += 1
                st.session_state.pontuacao += PENALIDADES_DICA[st.session_state.dicas_usadas]
                st.rerun()

    if st.session_state.dicas_usadas >= 1: st.warning(f"Dica 1: {enigma_atual['dica_1']} (-1000 pts)")
    if st.session_state.dicas_usadas >= 2: st.warning(f"Dica 2: {enigma_atual['dica_2']} (-2000 pts)")
    if st.session_state.dicas_usadas == 3: st.warning(f"Dica 3: {enigma_atual['dica_3']} (-3000 pts)")

    resposta_usuario = st.text_input("Qual é a sua resposta?")
    
    if st.button("Enviar Resposta"):
        if not resposta_usuario:
            st.warning("Por favor, digite uma resposta.")
        else:
            with st.spinner("A IA está avaliando..."):
                avaliacao = avaliar_resposta_ia(
                    enigma_atual['pergunta'], 
                    enigma_atual['resposta_correta'], 
                    resposta_usuario
                )
                
                if avaliacao['correta']:
                    st.session_state.acertou_fase = True
                    st.session_state.feedback_ia = avaliacao['feedback']
                    st.balloons()
                    st.rerun()
                else:
                    st.session_state.pontuacao += PENALIDADE_ERRO
                    st.error(f"Errou! {avaliacao['feedback']}")
                    st.write(f"Penalidade de {PENALIDADE_ERRO} pontos aplicada.")
                    
                if st.session_state.pontuacao <= 0:
                    st.session_state.pontuacao = 0
                    st.error("Você perdeu todos os seus pontos. Fim de jogo!")
                    if st.button("Reiniciar Jogo"):
                        st.session_state.clear()
                        st.rerun()