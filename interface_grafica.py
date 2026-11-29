# interface_grafica.py
# Versão Streamlit da interface gráfica, com animação do projétil.

import time

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from fisica import calcular_resultados, calcular_trajetoria, entrada_valida


# ---------------------------------------------------------------------------
# CONSTANTES
# ---------------------------------------------------------------------------

CORES_LANCAMENTOS = ["crimson", "darkorange", "seagreen", "purple", "teal", "goldenrod"]
MAX_SOBREPOSTOS = 2
FPS_ALVO = 30                   # frames por segundo da animação
VELOCIDADES_ANIM = [1, 2, 5]    # multiplicadores de velocidade da animação


# ---------------------------------------------------------------------------
# ESTADO DA SESSÃO
# ---------------------------------------------------------------------------

def _inicializar_estado(v0_init, theta_init, y0_init, g_init):
    ss = st.session_state
    ss.setdefault("lancamentos", [])
    ss.setdefault("modo_sobreposicao", False)
    ss.setdefault("ultimo_lancamento_normal", None)
    ss.setdefault("v0", v0_init)
    ss.setdefault("theta", theta_init)
    ss.setdefault("y0", y0_init)
    ss.setdefault("g", g_init)
    ss.setdefault("vel_anim", 1)


def _reiniciar_comparacao():
    ss = st.session_state
    ss["lancamentos"] = []
    ss["ultimo_lancamento_normal"] = None
    ss["modo_sobreposicao"] = False


# ---------------------------------------------------------------------------
# DESENHO DO GRÁFICO
# ---------------------------------------------------------------------------

def _desenhar_grafico(ponto_animado=None, lancamento_ativo=None):
    """Constrói a figura. Se `ponto_animado` for (x, y), desenha o projétil
    nessa posição. Se `lancamento_ativo` for fornecido (dict com x, y, cor),
    desenha essa trajetória como se fosse um lançamento persistido."""
    ss = st.session_state

    fig, ax = plt.subplots(figsize=(9, 5.5))

    # --- Lançamentos persistidos ---
    for entrada in ss["lancamentos"]:
        ax.plot(entrada["x"], entrada["y"], lw=2, color=entrada["cor"], alpha=0.9)

    # --- Lançamento ativo (durante a animação) ---
    if lancamento_ativo is not None:
        ax.plot(lancamento_ativo["x"], lancamento_ativo["y"],
                lw=2, color=lancamento_ativo["cor"], alpha=0.6, linestyle=":")

    # --- Curva de prévia (configuração atual) ---
    v0, theta, y0, g = ss["v0"], ss["theta"], ss["y0"], ss["g"]
    valido, _ = entrada_valida(v0, theta, y0, g)
    x_prev = y_prev = None
    if valido:
        x_prev, y_prev, _ = calcular_trajetoria(v0, theta, y0, g)
        cor_previa = "gray" if ss["modo_sobreposicao"] else "steelblue"
        estilo = "--" if ss["modo_sobreposicao"] else "-"
        ax.plot(x_prev, y_prev, lw=2, color=cor_previa, linestyle=estilo,
                label="Prévia" if ss["modo_sobreposicao"] else "Trajetória")

    # --- Ponto animado ---
    if ponto_animado is not None:
        ax.plot([ponto_animado[0]], [ponto_animado[1]], "o",
                color=lancamento_ativo["cor"] if lancamento_ativo else "steelblue",
                markersize=10, zorder=5)

    ax.set_xlabel("Distância horizontal x (m)")
    ax.set_ylabel("Altura y (m)")
    ax.set_title("Lançamento de Projétil - Trajetória")
    ax.grid(True, alpha=0.3)

    # --- Escala comum no modo sobreposição ---
    xs_all, ys_all = [], []
    for e in ss["lancamentos"]:
        xs_all.append(e["x"]); ys_all.append(e["y"])
    if lancamento_ativo is not None:
        xs_all.append(lancamento_ativo["x"]); ys_all.append(lancamento_ativo["y"])
    if x_prev is not None:
        xs_all.append(x_prev); ys_all.append(y_prev)

    if xs_all:
        xs = np.concatenate(xs_all); ys = np.concatenate(ys_all)
        ax.set_xlim(0, max(xs.max() * 1.1, 1))
        ax.set_ylim(0, max(ys.max() * 1.2, 1))

    ax.set_aspect("equal", adjustable="datalim")
    fig.tight_layout()
    return fig


def _tabela_comparativa():
    ss = st.session_state
    if not ss["lancamentos"]:
        return None
    linhas = []
    for i, entrada in enumerate(ss["lancamentos"], start=1):
        v0, theta_graus, y0, g = entrada["params"]
        t_voo, y_max, alcance = entrada["resultados"]
        linhas.append({
            "#": i,
            "v0 (m/s)": round(v0, 1),
            "θ (°)": round(theta_graus, 1),
            "y0 (m)": round(y0, 1),
            "g (m/s²)": round(g, 2),
            "R (m)": round(alcance, 2),
            "ymax (m)": round(y_max, 2),
            "tvoo (s)": round(t_voo, 2),
            "_cor": entrada["cor"],
        })
    return linhas


# ---------------------------------------------------------------------------
# ANIMAÇÃO
# ---------------------------------------------------------------------------

def _animar_lancamento(placeholder_grafico, x, y, tempos, t_voo, cor,
                       velocidade=1):
    """Anima o projétil em tempo real: com velocidade 1x, a duração da
    animação é igual ao tempo de voo calculado. Com velocidade N, dura
    t_voo / N. Se a renderização atrasar, frames são pulados em vez de a
    animação se alongar."""
    lancamento_ativo = {"x": x, "y": y, "cor": cor}
    intervalo = 1.0 / FPS_ALVO

    inicio = time.perf_counter()
    while True:
        decorrido = (time.perf_counter() - inicio) * velocidade
        terminou = decorrido >= t_voo
        t_sim = t_voo if terminou else decorrido

        # Posição interpolada no instante t_sim (movimento suave)
        px = float(np.interp(t_sim, tempos, x))
        py = float(np.interp(t_sim, tempos, y))

        fig = _desenhar_grafico(
            ponto_animado=(px, py),
            lancamento_ativo=lancamento_ativo,
        )
        placeholder_grafico.pyplot(fig, use_container_width=True)
        plt.close(fig)

        if terminou:
            break

        # Espera o resto do intervalo do frame (se sobrar tempo)
        gasto = (time.perf_counter() - inicio) - decorrido / velocidade
        espera = intervalo - gasto
        if espera > 0:
            time.sleep(espera)


# ---------------------------------------------------------------------------
# CALLBACKS
# ---------------------------------------------------------------------------

def _on_slider_change():
    ss = st.session_state
    if (ss["modo_sobreposicao"]
            and len(ss["lancamentos"]) >= MAX_SOBREPOSTOS):
        _reiniciar_comparacao()


def _lancar(placeholder_grafico):
    """Callback do botão Lançar: anima o projétil e persiste o lançamento."""
    ss = st.session_state
    v0, theta, y0, g = ss["v0"], ss["theta"], ss["y0"], ss["g"]

    valido, mensagem = entrada_valida(v0, theta, y0, g)
    if not valido:
        st.error(mensagem)
        return

    x, y, tempos = calcular_trajetoria(v0, theta, y0, g)
    t_voo, y_max, alcance = calcular_resultados(v0, theta, y0, g)

    # --- Decide a cor e o destino do lançamento ---
    if ss["modo_sobreposicao"]:
        if len(ss["lancamentos"]) >= MAX_SOBREPOSTOS:
            _reiniciar_comparacao()
        cor = CORES_LANCAMENTOS[len(ss["lancamentos"]) % len(CORES_LANCAMENTOS)]
        destino = "sobreposicao"
    else:
        # Modo normal: substitui o lançamento exibido
        ss["lancamentos"] = []
        cor = CORES_LANCAMENTOS[0]
        destino = "normal"

    # --- Roda a animação ---
    velocidade = ss.get("vel_anim_slider", ss["vel_anim"])
    _animar_lancamento(placeholder_grafico, x, y, tempos, t_voo, cor,
                       velocidade=velocidade)

    # --- Persiste o resultado final ---
    entrada = {
        "x": x, "y": y,
        "params": (v0, theta, y0, g),
        "resultados": (t_voo, y_max, alcance),
        "cor": cor,
    }
    if destino == "sobreposicao":
        ss["lancamentos"].append(entrada)
    else:
        ss["ultimo_lancamento_normal"] = entrada
        ss["lancamentos"] = [entrada]

    # Força o rerun para refletir o estado final + habilitar o botão Sobrepor
    st.rerun()


def _alternar_sobreposicao():
    ss = st.session_state
    if ss["ultimo_lancamento_normal"] is None:
        st.warning("Faça um lançamento primeiro antes de comparar.")
        return
    if ss["modo_sobreposicao"] and ss["lancamentos"]:
        return
    ss["modo_sobreposicao"] = True
    primeiro = ss["ultimo_lancamento_normal"]
    ss["lancamentos"] = [{
        "x": primeiro["x"], "y": primeiro["y"],
        "params": primeiro["params"],
        "resultados": primeiro["resultados"],
        "cor": CORES_LANCAMENTOS[0],
    }]


# ---------------------------------------------------------------------------
# PONTO DE ENTRADA
# ---------------------------------------------------------------------------

def iniciar_interface(v0_init=40.0, theta_init=45.0, y0_init=0.0, g_init=9.8):
    st.set_page_config(page_title="Lançamento de Projétil", layout="wide")
    st.title("🚀 Lançamento de Projétil")

    _inicializar_estado(v0_init, theta_init, y0_init, g_init)
    ss = st.session_state

    col_esq, col_dir = st.columns([1, 2], gap="large")

    with col_esq:
        st.subheader("Parâmetros")
        ss["v0"] = st.slider("v0 (m/s)", 5.0, 150.0, float(ss["v0"]),
                             step=0.5, key="v0_slider", on_change=_on_slider_change)
        ss["theta"] = st.slider("θ (graus)", 1.0, 89.0, float(ss["theta"]),
                                step=0.5, key="theta_slider", on_change=_on_slider_change)
        ss["y0"] = st.slider("y0 (m)", 0.0, 50.0, float(ss["y0"]),
                             step=0.5, key="y0_slider", on_change=_on_slider_change)
        ss["g"] = st.slider("g (m/s²)", 1.6, 24.8, float(ss["g"]),
                            step=0.1, key="g_slider", on_change=_on_slider_change)

        valido, mensagem = entrada_valida(ss["v0"], ss["theta"], ss["y0"], ss["g"])
        if not valido:
            st.error(mensagem)
        else:
            t_voo, y_max, alcance = calcular_resultados(
                ss["v0"], ss["theta"], ss["y0"], ss["g"])
            st.info(
                f"**Alcance R** = {alcance:.2f} m  \n"
                f"**Altura máxima ymax** = {y_max:.2f} m  \n"
                f"**Tempo de voo** = {t_voo:.2f} s"
            )

        # --- Velocidade da animação (1x = tempo real, igual ao tempo de voo) ---
        ss["vel_anim"] = st.select_slider(
            "Velocidade da animação",
            options=VELOCIDADES_ANIM,
            value=ss["vel_anim"],
            format_func=lambda v: f"{v}x",
            key="vel_anim_slider",
        )
        if valido:
            st.caption(
                f"Duração da animação: {t_voo / ss['vel_anim']:.2f} s"
                + (" (tempo real)" if ss["vel_anim"] == 1 else "")
            )

        st.divider()

    # O placeholder do gráfico precisa existir ANTES dos botões, para que o
    # callback de _lancar possa desenhar nele. Fica na coluna da direita.
    with col_dir:
        st.subheader("Trajetória")
        placeholder_grafico = st.empty()

    # Agora os botões (na coluna esquerda) podem referenciar o placeholder
    with col_esq:
        b1, b2 = st.columns(2)
        with b1:
            st.button(
                "🎯 Lançar",
                on_click=_lancar,
                args=(placeholder_grafico,),
                use_container_width=True,
                disabled=not valido,
            )
        with b2:
            if ss["ultimo_lancamento_normal"] is not None or ss["modo_sobreposicao"]:
                label = "🔀 Sobrepor: ON" if ss["modo_sobreposicao"] else "🔀 Sobrepor"
                st.button(
                    label, on_click=_alternar_sobreposicao,
                    use_container_width=True,
                    disabled=ss["modo_sobreposicao"] and bool(ss["lancamentos"]),
                )

        if ss["modo_sobreposicao"]:
            st.caption(
                f"Modo comparação: {len(ss['lancamentos'])}/{MAX_SOBREPOSTOS} "
                "lançamentos. Mexer num slider após o limite reinicia a comparação."
            )

        if st.button("🔄 Resetar tudo", use_container_width=True):
            _reiniciar_comparacao()
            ss["v0"], ss["theta"], ss["y0"], ss["g"] = (
                v0_init, theta_init, y0_init, g_init)
            ss["vel_anim"] = 1
            for k in ("v0_slider", "theta_slider", "y0_slider", "g_slider",
                      "vel_anim_slider"):
                ss.pop(k, None)
            st.rerun()

    # Desenho inicial (fora do callback): gráfico de prévia + tabela
    fig = _desenhar_grafico()
    placeholder_grafico.pyplot(fig, use_container_width=True)
    plt.close(fig)

    with col_dir:
        st.subheader("Comparação de lançamentos")
        linhas = _tabela_comparativa()
        if linhas is None:
            st.caption('Faça um lançamento e clique em "Sobrepor" para comparar.')
        else:
            df = pd.DataFrame(linhas).drop(columns=["_cor"])
            emoji = {"crimson": "🟥", "darkorange": "🟧", "seagreen": "🟩",
                     "purple": "🟪", "teal": "🟦", "goldenrod": "🟨"}
            df["#"] = [
                f"{emoji.get(linha['_cor'], '⬛')} {i}"
                for i, linha in zip(df["#"], linhas)
            ]
            st.dataframe(df, use_container_width=True, hide_index=True)