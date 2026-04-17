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
    Você é o juiz de um jogo de enigmas. Avalie se a resposta está correta semanticamente (aceite sinônimos e erros de digitação leves).
    Enigma: {pergunta}
    Resposta Correta Esperada: {resposta_correta}
    Resposta do Usuário: {resposta_usuario}
    Responda EXCLUSIVAMENTE com um JSON válido:
    {{"correta": true ou false, "feedback": "mensagem divertida explicando o motivo"}}
    """
    data = {
        "model": "openai/gpt-3.5-turbo",
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"}
    }
    try:
        response = requests.post(url, headers=headers, json=data)
        return json.loads(response.json()['choices'][0]['message']['content'])
    except Exception as e:
        return {"correta": False, "feedback": f"Erro de comunicação: {e}"}

PONTOS_INICIAIS = {"Fácil": 5000, "Médio": 10000, "Difícil": 15000}
PENALIDADE_ERRO = -1000
PENALIDADES_DICA = [0, -1000, -2000, -3000]

if 'usuario_id' not in st.session_state: st.session_state.usuario_id = None
if 'usuario_nome' not in st.session_state: st.session_state.usuario_nome = None
if 'pontuacao' not in st.session_state: st.session_state.pontuacao = 0
if 'dicas_usadas' not in st.session_state: st.session_state.dicas_usadas = 0
if 'enigma_atual_id' not in st.session_state: st.session_state.enigma_atual_id = 1
if 'acertou_fase' not in st.session_state: st.session_state.acertou_fase = False
if 'feedback_ia' not in st.session_state: st.session_state.feedback_ia = ""

st.title("Jogo de Enigmas com IA")

with st.sidebar:
    st.header("Top Jogadores")
    try:
        ranking_db = supabase.table("usuario").select("nome_jogador, pontuacao_total").order("pontuacao_total", desc=True).limit(5).execute()
        for p in ranking_db.data:
            st.write(f"**{p['nome_jogador']}** - {p['pontuacao_total']} pts")
    except:
        st.write("Erro ao carregar ranking.")

if st.session_state.usuario_id is None:
    st.subheader("Bem-vindo! Identifique-se para jogar:")
    nome_input = st.text_input("Qual o seu nome ou apelido?")
    
    if st.button("Começar Aventura"):
        if nome_input:
            user_db = supabase.table("usuario").select("*").eq("nome_jogador", nome_input).execute()
            if len(user_db.data) > 0:
                st.session_state.usuario_id = user_db.data[0]['id']
                st.session_state.usuario_nome = user_db.data[0]['nome_jogador']
            else:
                novo_user = supabase.table("usuario").insert({"nome_jogador": nome_input}).execute()
                st.session_state.usuario_id = novo_user.data[0]['id']
                st.session_state.usuario_nome = novo_user.data[0]['nome_jogador']
            st.rerun()
        else:
            st.warning("Digite um nome para entrar no ranking!")
    st.stop()


st.write(f"Jogador: **{st.session_state.usuario_nome}**")

try:
    resposta_db = supabase.table("enigma").select("*").eq("id", st.session_state.enigma_atual_id).execute()
    

    if len(resposta_db.data) == 0:
        st.balloons()
        st.success(f"VITÓRIA! Você finalizou o jogo com {st.session_state.pontuacao} pontos!")
        
        user_atual = supabase.table("usuario").select("pontuacao_total").eq("id", st.session_state.usuario_id).execute()
        nova_pontuacao = user_atual.data[0]['pontuacao_total'] + st.session_state.pontuacao
        supabase.table("usuario").update({"pontuacao_total": nova_pontuacao}).eq("id", st.session_state.usuario_id).execute()
        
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

st.write(f"**Nível:** {enigma_atual['nivel']} | **Pontuação da Rodada:** {st.session_state.pontuacao}")
st.divider()

if st.session_state.acertou_fase:
    st.success(f"Acertou! {st.session_state.feedback_ia}")
    if st.button("Próximo Enigma"):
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

    col_dica, col_espaco = st.columns([1, 3])
    with col_dica:
        if st.button(f"Pedir Dica ({st.session_state.dicas_usadas}/3)"):
            if st.session_state.dicas_usadas < 3:
                st.session_state.dicas_usadas += 1
                st.session_state.pontuacao += PENALIDADES_DICA[st.session_state.dicas_usadas]
                st.rerun()

    if st.session_state.dicas_usadas >= 1: st.warning(f" Dica 1: {enigma_atual['dica_1']} (-1000 pts)")
    if st.session_state.dicas_usadas >= 2: st.warning(f" Dica 2: {enigma_atual['dica_2']} (-2000 pts)")
    if st.session_state.dicas_usadas == 3: st.warning(f" Dica 3: {enigma_atual['dica_3']} (-3000 pts)")

    resposta_usuario = st.text_input("Sua resposta:")
    
    if st.button("Enviar"):
        if resposta_usuario:
            with st.spinner("IA avaliando..."):
                avaliacao = avaliar_resposta_ia(enigma_atual['pergunta'], enigma_atual['resposta_correta'], resposta_usuario)
                
                supabase.table("tentativa").insert({
                    "enigma_id": enigma_atual['id'],
                    "resposta_usuario": resposta_usuario,
                    "resultado": avaliacao['correta']
                }).execute()
                
                if avaliacao['correta']:
                    st.session_state.acertou_fase = True
                    st.session_state.feedback_ia = avaliacao['feedback']
                    st.rerun()
                else:
                    st.session_state.pontuacao += PENALIDADE_ERRO
                    st.error(f" Errou! {avaliacao['feedback']}")
                    
                if st.session_state.pontuacao <= 0:
                    st.session_state.pontuacao = 0
                    st.error("Você perdeu todos os pontos. Fim de jogo!")
                    if st.button("Reiniciar"):
                        st.session_state.clear()
                        st.rerun()