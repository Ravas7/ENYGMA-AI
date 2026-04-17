import streamlit as st
import requests
import json
from supabase import create_client, Client


SUPABASE_URL = "SUA_URL_DO_SUPABASE_AQUI"
SUPABASE_KEY = "SUA_CHAVE_ANON_DO_SUPABASE_AQUI"
OPENROUTER_API_KEY = "SUA_CHAVE_DO_OPENROUTER_AQUI"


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
    {{"correta": true ou false, "feedback": "uma mensagem divertida e inteligente explicando se ele acertou ou errou e o porquê"}}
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


st.title("🧠 Jogo de Enigmas com IA")


try:
    resposta_db = supabase.table("enigma").select("*").eq("id", 1).execute()
    enigma_atual = resposta_db.data[0]
except:
    st.error("Erro ao conectar com o Supabase. Verifique suas credenciais.")
    st.stop()

if st.session_state.pontuacao == 0 and st.session_state.dicas_usadas == 0:
    st.session_state.pontuacao = PONTOS_INICIAIS[enigma_atual['nivel']]

st.write(f"**Nível:** {enigma_atual['nivel']} | **Pontuação Atual:** {st.session_state.pontuacao}")
st.divider()

st.subheader("O Enigma:")
st.info(enigma_atual['pergunta'])

st.write("---")
col_dica, col_espaco = st.columns([1, 3])
with col_dica:
    if st.button(f"Pedir Dica ({st.session_state.dicas_usadas}/3)"):
        if st.session_state.dicas_usadas < 3:
            st.session_state.dicas_usadas += 1
            penalidade = PENALIDADES_DICA[st.session_state.dicas_usadas]
            st.session_state.pontuacao += penalidade 
            st.rerun()

if st.session_state.dicas_usadas >= 1:
    st.warning(f"💡 Dica 1: {enigma_atual['dica_1']} (Custo: 1000 pts)")
if st.session_state.dicas_usadas >= 2:
    st.warning(f"💡 Dica 2: {enigma_atual['dica_2']} (Custo: 2000 pts)")
if st.session_state.dicas_usadas == 3:
    st.warning(f"💡 Dica 3: {enigma_atual['dica_3']} (Custo: 3000 pts)")


resposta_usuario = st.text_input("Qual é a sua resposta?")
if st.button("Enviar Resposta"):
    if not resposta_usuario:
        st.warning("Por favor, digite uma resposta.")
    else:
        with st.spinner("A IA está avaliando sua resposta..."):
           
            avaliacao = avaliar_resposta_ia(
                enigma_atual['pergunta'], 
                enigma_atual['resposta_correta'], 
                resposta_usuario
            )
            

            if avaliacao['correta']:
                st.success(f"🎉 **Acertou!** {avaliacao['feedback']}")
                st.balloons()

            else:
                st.session_state.pontuacao += PENALIDADE_ERRO
                st.error(f"❌ **Errou!** {avaliacao['feedback']}")
                st.write(f"Penalidade de {PENALIDADE_ERRO} pontos aplicada.")


            if st.session_state.pontuacao <= 0:
                st.session_state.pontuacao = 0
                st.error("💀 Você perdeu todos os seus pontos. Fim de jogo!")
