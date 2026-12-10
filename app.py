import csv
import io
import os
import shutil
import zipfile
from datetime import datetime

import streamlit as st

# =========================================================
# VELA E MAR HOTEL - Sistema de gestão de hospedagens
# Python + Streamlit + arquivos CSV (módulo csv do Python)
# =========================================================

st.set_page_config(page_title="Vela e Mar Hotel", page_icon="⛵", layout="wide")

# ---------------- CONFIGURAÇÕES ----------------
ARQUIVO_LOGO = "logo_fundo_escuro.png"
PASTA_BACKUPS = "backups"

ARQUIVO_QUARTOS = "quartos.csv"
ARQUIVO_HOSPEDAGENS = "hospedagens.csv"
ARQUIVO_CONSUMOS = "consumos.csv"

COLUNAS_QUARTOS = ["numero", "categoria", "diaria", "status"]
COLUNAS_HOSPEDAGENS = [
    "id", "hospede", "cpf", "quarto", "dias",
    "valor_diaria", "extras", "descricao_extras",
    "status", "data_checkin", "data_checkout",
    "total_diarias", "desconto", "total_pago"
]
COLUNAS_CONSUMOS = ["hospedagem_id", "quarto", "descricao", "valor", "data"]

# Cada tabela do sistema: nome na memória -> (arquivo, colunas)
TABELAS = {
    "quartos": (ARQUIVO_QUARTOS, COLUNAS_QUARTOS),
    "hospedagens": (ARQUIVO_HOSPEDAGENS, COLUNAS_HOSPEDAGENS),
    "consumos": (ARQUIVO_CONSUMOS, COLUNAS_CONSUMOS),
}

TOTAL_QUARTOS_HOTEL = 30          # o hotel tem os quartos 01 a 30
CATEGORIAS = ["Standard", "Luxo", "Suíte"]
LIMITE_DIARIAS_DESCONTO = 5       # mais de 5 diárias ganha desconto
PERCENTUAL_DESCONTO = 0.10        # 10% sobre o valor das diárias
COR_DOURADO = "#C9962B"
COR_AZUL = "#0F2A4A"


# =========================================================
# CONVERSÕES
# =========================================================

def para_float(valor):
    """Converte para número decimal; se não conseguir, devolve 0.0."""
    try:
        return float(valor)
    except (TypeError, ValueError):
        return 0.0


def para_int(valor):
    """Converte para número inteiro; se não conseguir, devolve 0."""
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return 0


def somente_digitos(texto):
    return "".join(c for c in str(texto) if c.isdigit())


def agora_texto():
    return datetime.now().strftime("%d/%m/%Y %H:%M")


# =========================================================
# ARQUIVOS CSV
# =========================================================

def carregar_csv(arquivo, colunas):
    """Lê o CSV e devolve uma lista de dicionários.
    Tudo chega como texto, então zeros à esquerda (CPF 012..., quarto 05) não se perdem."""
    if not os.path.exists(arquivo):
        return []
    lista = []
    with open(arquivo, "r", encoding="utf-8-sig", newline="") as f:
        for linha in csv.DictReader(f):
            lista.append({coluna: (linha.get(coluna) or "") for coluna in colunas})
    return lista


def salvar_csv(arquivo, dados, colunas):
    """Grava primeiro num arquivo temporário e só depois troca pelo original.
    Assim, se o programa fechar no meio, o arquivo antigo não fica corrompido."""
    temporario = arquivo + ".tmp"
    with open(temporario, "w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=colunas, extrasaction="ignore")
        escritor.writeheader()
        escritor.writerows(dados)
    os.replace(temporario, arquivo)


def salvar_tudo():
    for nome, (arquivo, colunas) in TABELAS.items():
        salvar_csv(arquivo, st.session_state[nome], colunas)


def converter_tipos():
    """Os CSVs são lidos como texto; aqui os campos numéricos viram números."""
    for q in st.session_state.quartos:
        q["diaria"] = para_float(q["diaria"])
    for h in st.session_state.hospedagens:
        h["dias"] = para_int(h["dias"])
        for campo in ["valor_diaria", "extras", "total_diarias", "desconto", "total_pago"]:
            h[campo] = para_float(h[campo])
    for c in st.session_state.consumos:
        c["valor"] = para_float(c["valor"])


def carregar_dados():
    """Carrega os três arquivos só na primeira execução da sessão."""
    if "quartos" in st.session_state:
        return
    for nome, (arquivo, colunas) in TABELAS.items():
        st.session_state[nome] = carregar_csv(arquivo, colunas)
    converter_tipos()


# =========================================================
# BACKUP
# =========================================================

def criar_backup():
    """Copia os CSVs para backups/AAAA-MM-DD_HH-MM-SS e devolve o nome da pasta."""
    salvar_tudo()
    nome_pasta = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    destino = os.path.join(PASTA_BACKUPS, nome_pasta)
    os.makedirs(destino, exist_ok=True)
    for arquivo, _ in TABELAS.values():
        if os.path.exists(arquivo):
            shutil.copy2(arquivo, destino)
    return nome_pasta


def listar_backups():
    if not os.path.isdir(PASTA_BACKUPS):
        return []
    return sorted(os.listdir(PASTA_BACKUPS), reverse=True)


def gerar_zip_dados():
    """Monta um arquivo .zip na memória com os CSVs, para baixar pelo navegador."""
    salvar_tudo()
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as zip_arquivo:
        for arquivo, _ in TABELAS.values():
            if os.path.exists(arquivo):
                zip_arquivo.write(arquivo)
    return memoria.getvalue()


# =========================================================
# MENSAGENS
# O st.rerun() recarrega a página e apagaria um st.success() comum,
# por isso a mensagem fica guardada e aparece depois do recarregamento.
# =========================================================

def avisar(mensagem, tipo="sucesso"):
    st.session_state.aviso = (tipo, mensagem)


def mostrar_aviso():
    if "aviso" in st.session_state:
        tipo, mensagem = st.session_state.pop("aviso")
        if tipo == "sucesso":
            st.success(mensagem, icon=":material/check_circle:")
        else:
            st.error(mensagem, icon=":material/error:")


# =========================================================
# FORMATAÇÃO
# =========================================================

def formatar_moeda(valor):
    """1234.5 -> 'R$ 1.234,50'"""
    texto = f"R$ {para_float(valor):,.2f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def mascarar_cpf(digitos):
    """Coloca pontos e traço conforme a quantidade de números: 123.456.789-01"""
    digitos = digitos[:11]
    resultado = digitos[:3]
    if len(digitos) > 3:
        resultado += "." + digitos[3:6]
    if len(digitos) > 6:
        resultado += "." + digitos[6:9]
    if len(digitos) > 9:
        resultado += "-" + digitos[9:]
    return resultado


def formatar_numero_quarto(numero):
    """'5' -> '05'; números que não são só algarismos ficam como estão."""
    numero = str(numero).strip()
    return f"{int(numero):02d}" if numero.isdigit() else numero


# =========================================================
# CONSULTAS NAS LISTAS
# =========================================================

def buscar_quarto(numero):
    alvo = formatar_numero_quarto(numero)
    for quarto in st.session_state.quartos:
        if formatar_numero_quarto(quarto["numero"]) == alvo:
            return quarto
    return None


def quartos_ordenados(status=None):
    lista = [q for q in st.session_state.quartos if status is None or q["status"] == status]
    return sorted(lista, key=lambda q: (para_int(q["numero"]), str(q["numero"])))


def numeros_disponiveis_para_cadastro():
    """Números de 01 a 30 que ainda não foram cadastrados."""
    numeros = []
    for i in range(1, TOTAL_QUARTOS_HOTEL + 1):
        numero = f"{i:02d}"
        if buscar_quarto(numero) is None:
            numeros.append(numero)
    return numeros


def hospedagens_com_status(status):
    return [h for h in st.session_state.hospedagens if h["status"] == status]


def hospedagem_ativa_do_quarto(numero):
    for h in hospedagens_com_status("Ativa"):
        if formatar_numero_quarto(h["quarto"]) == formatar_numero_quarto(numero):
            return h
    return None


def opcoes_hospedagens_ativas():
    """Dicionário 'Quarto 05 • Nome' -> hospedagem, usado em várias telas."""
    ativas = sorted(hospedagens_com_status("Ativa"), key=lambda h: para_int(h["quarto"]))
    return {f"Quarto {formatar_numero_quarto(h['quarto'])} • {h['hospede']}": h for h in ativas}


def resumo_hotel():
    """Calcula todos os números do painel e dos relatórios em um só lugar."""
    total = len(st.session_state.quartos)
    ocupados = len(quartos_ordenados("Ocupado"))
    finalizadas = hospedagens_com_status("Finalizada")
    return {
        "total": total,
        "ocupados": ocupados,
        "livres": total - ocupados,
        "taxa": (ocupados / total * 100) if total > 0 else 0,
        "ativas": len(hospedagens_com_status("Ativa")),
        "finalizadas": finalizadas,
        "receita": sum(h["total_pago"] for h in finalizadas),
        "receita_extras": sum(h["extras"] for h in finalizadas),
        "descontos": sum(h["desconto"] for h in finalizadas),
    }


# =========================================================
# REGRA DE NEGÓCIO PRINCIPAL
# =========================================================

def calcular_checkout(valor_diaria, dias, extras):
    """Total = diárias - desconto + consumos extras.
    O desconto de 10% vale só sobre as diárias, para mais de 5 diárias."""
    total_diarias = para_float(valor_diaria) * para_int(dias)
    desconto = 0.0
    if para_int(dias) > LIMITE_DIARIAS_DESCONTO:
        desconto = total_diarias * PERCENTUAL_DESCONTO
    total = total_diarias - desconto + para_float(extras)
    return round(total_diarias, 2), round(desconto, 2), round(total, 2)


# =========================================================
# VALIDAÇÕES
# Cada função devolve a mensagem de erro, ou "" se estiver tudo certo.
# =========================================================

def validar_nome(nome):
    if not nome:
        return "Informe o nome do hóspede."
    if len(nome.split()) < 2:
        return "Informe nome e sobrenome."
    for letra in nome:
        if not (letra.isalpha() or letra in " '-"):
            return "O nome deve conter apenas letras."
    return ""


def validar_cpf(cpf):
    if len(cpf) != 11:
        return "O CPF precisa ter 11 números."
    for h in hospedagens_com_status("Ativa"):
        if h["cpf"] == cpf:
            return "Este CPF já possui uma hospedagem ativa."
    return ""


def validar_valor(valor, nome_campo):
    if valor <= 0:
        return f"{nome_campo} deve ser maior que zero."
    return ""


# =========================================================
# COMPONENTES VISUAIS
# =========================================================

def mostrar_tabela(dados, vazio="Nenhum registro encontrado."):
    if dados:
        st.dataframe(dados, width="stretch", hide_index=True)
    else:
        st.info(vazio)


def tabela_quartos(lista):
    dados = []
    for q in lista:
        hospedagem = hospedagem_ativa_do_quarto(q["numero"])
        dados.append({
            "Quarto": formatar_numero_quarto(q["numero"]),
            "Categoria": q["categoria"],
            "Diária": formatar_moeda(q["diaria"]),
            "Status": q["status"],
            "Hóspede": hospedagem["hospede"] if hospedagem else "-",
        })
    mostrar_tabela(dados, "Nenhum quarto encontrado.")


def tabela_hospedagens(lista):
    dados = []
    for h in lista:
        dados.append({
            "Hóspede": h["hospede"],
            "CPF": mascarar_cpf(h["cpf"]),
            "Quarto": formatar_numero_quarto(h["quarto"]),
            "Diárias": h["dias"],
            "Extras": formatar_moeda(h["extras"]),
            "Total pago": formatar_moeda(h["total_pago"]) if h["status"] == "Finalizada" else "-",
            "Check-in": h["data_checkin"],
            "Check-out": h["data_checkout"] or "-",
            "Status": h["status"],
        })
    mostrar_tabela(dados, "Nenhuma hospedagem encontrada.")


def mapa_quartos(por_linha=6):
    """Mostra cada quarto como um cartão colorido (verde = livre, vermelho = ocupado)."""
    quartos = quartos_ordenados()
    if not quartos:
        st.info("Nenhum quarto cadastrado. Cadastre em **Quartos**.")
        return
    for inicio in range(0, len(quartos), por_linha):
        colunas = st.columns(por_linha)
        for coluna, quarto in zip(colunas, quartos[inicio:inicio + por_linha]):
            with coluna.container(border=True):
                st.markdown(f"**Quarto {formatar_numero_quarto(quarto['numero'])}**")
                st.caption(f"{quarto['categoria']} • {formatar_moeda(quarto['diaria'])}")
                if quarto["status"] == "Livre":
                    st.markdown(":green[● Livre]")
                else:
                    hospedagem = hospedagem_ativa_do_quarto(quarto["numero"])
                    nome = hospedagem["hospede"].split()[0] if hospedagem else ""
                    st.markdown(f":red[● Ocupado] {nome}")


def cabecalho(icone, titulo, subtitulo):
    st.title(f":material/{icone}: {titulo}")
    st.caption(subtitulo)


# =========================================================
# TELA: PAINEL
# =========================================================

def tela_painel():
    cabecalho("dashboard", "Painel", f"Visão geral do hotel • {datetime.now().strftime('%d/%m/%Y')}")
    r = resumo_hotel()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Taxa de ocupação", f"{r['taxa']:.1f}%", border=True)
    c2.metric("Quartos ocupados", r["ocupados"], border=True)
    c3.metric("Quartos disponíveis", r["livres"], border=True)
    c4.metric("Receita total", formatar_moeda(r["receita"]), border=True)

    st.progress(r["taxa"] / 100, text=f"{r['ocupados']} de {r['total']} quartos ocupados")
    if r["total"] > 0 and r["livres"] == 0:
        st.warning("Capacidade máxima atingida: todos os quartos estão ocupados.")

    st.subheader("Mapa dos quartos")
    mapa_quartos()


# =========================================================
# TELA: QUARTOS
# =========================================================

def tela_quartos():
    cabecalho("bed", "Quartos", f"O hotel possui quartos numerados de 01 a {TOTAL_QUARTOS_HOTEL}.")
    aba_cadastro, aba_catalogo, aba_editar = st.tabs(["Cadastrar", "Catálogo", "Editar ou remover"])

    with aba_cadastro:
        disponiveis = numeros_disponiveis_para_cadastro()
        if not disponiveis:
            st.info(f"Todos os {TOTAL_QUARTOS_HOTEL} quartos já estão cadastrados.")
        else:
            with st.form("form_quarto", clear_on_submit=True, border=True):
                numeros = st.multiselect("Quartos", disponiveis, placeholder="Escolha um ou mais quartos")
                col1, col2 = st.columns(2)
                categoria = col1.selectbox("Categoria", CATEGORIAS)
                diaria = col2.number_input("Valor da diária (R$)", min_value=0.0, value=150.0, step=10.0)
                enviar = st.form_submit_button("Cadastrar", type="primary")

            if enviar:
                erro = "Escolha pelo menos um quarto." if not numeros else validar_valor(diaria, "A diária")
                if erro:
                    st.error(erro)
                else:
                    for numero in numeros:
                        st.session_state.quartos.append({
                            "numero": numero, "categoria": categoria,
                            "diaria": float(diaria), "status": "Livre"
                        })
                    salvar_tudo()
                    avisar(f"{len(numeros)} quarto(s) cadastrado(s): {', '.join(numeros)}.")
                    st.rerun()

    with aba_catalogo:
        col1, col2 = st.columns(2)
        filtro_categorias = col1.multiselect("Categorias", CATEGORIAS, default=CATEGORIAS)
        filtro_status = col2.selectbox("Status", ["Todos", "Livre", "Ocupado"])
        filtrados = [q for q in quartos_ordenados()
                     if q["categoria"] in filtro_categorias and filtro_status in ("Todos", q["status"])]
        tabela_quartos(filtrados)

    with aba_editar:
        livres = quartos_ordenados("Livre")
        if not livres:
            st.info("Só quartos livres podem ser editados ou removidos.")
            return
        escolhido = st.selectbox("Quarto", [formatar_numero_quarto(q["numero"]) for q in livres])
        quarto = buscar_quarto(escolhido)
        indice = CATEGORIAS.index(quarto["categoria"]) if quarto["categoria"] in CATEGORIAS else 0

        with st.form("form_editar", border=True):
            col1, col2 = st.columns(2)
            nova_categoria = col1.selectbox("Categoria", CATEGORIAS, index=indice)
            nova_diaria = col2.number_input("Valor da diária (R$)", min_value=0.0,
                                            value=float(quarto["diaria"]), step=10.0)
            salvar = st.form_submit_button("Salvar alterações", type="primary")

        if salvar:
            erro = validar_valor(nova_diaria, "A diária")
            if erro:
                st.error(erro)
            else:
                quarto["categoria"] = nova_categoria
                quarto["diaria"] = float(nova_diaria)
                salvar_tudo()
                avisar(f"Quarto {escolhido} atualizado.")
                st.rerun()

        confirmar = st.checkbox(f"Confirmo a remoção do quarto {escolhido}")
        if st.button("Remover quarto", disabled=not confirmar):
            st.session_state.quartos.remove(quarto)
            salvar_tudo()
            avisar(f"Quarto {escolhido} removido.")
            st.rerun()


# =========================================================
# TELA: CHECK-IN
# Sem st.form aqui, porque o CPF precisa do on_change para se formatar sozinho.
# =========================================================

def ao_digitar_cpf():
    """Roda quando o usuário termina de digitar o CPF: aplica pontos e traço."""
    st.session_state.ci_cpf = mascarar_cpf(somente_digitos(st.session_state.ci_cpf))


def realizar_checkin(opcoes):
    nome = " ".join(st.session_state.ci_nome.split())
    cpf = somente_digitos(st.session_state.ci_cpf)
    quarto = opcoes.get(st.session_state.ci_quarto)

    erro = validar_nome(nome) or validar_cpf(cpf)
    if not erro and (quarto is None or quarto["status"] != "Livre"):
        erro = "Escolha um quarto livre."
    if erro:
        avisar(erro, "erro")
        return

    agora = datetime.now()
    st.session_state.hospedagens.append({
        "id": agora.strftime("%Y%m%d%H%M%S%f"),
        "hospede": nome.title(),
        "cpf": cpf,
        "quarto": formatar_numero_quarto(quarto["numero"]),
        "dias": int(st.session_state.ci_dias),
        "valor_diaria": float(quarto["diaria"]),
        "extras": 0.0,
        "descricao_extras": "",
        "status": "Ativa",
        "data_checkin": agora_texto(),
        "data_checkout": "",
        "total_diarias": 0.0,
        "desconto": 0.0,
        "total_pago": 0.0,
    })
    quarto["status"] = "Ocupado"
    salvar_tudo()
    avisar(f"Check-in realizado: {nome.title()} no quarto {formatar_numero_quarto(quarto['numero'])}.")
    st.session_state.ci_nome = ""   # limpa os campos para o próximo hóspede
    st.session_state.ci_cpf = ""
    st.session_state.ci_dias = 1


def tela_checkin():
    cabecalho("login", "Check-in", "Registre a entrada do hóspede em um quarto livre.")
    livres = quartos_ordenados("Livre")
    if not livres:
        st.warning("Não há quartos livres no momento.")
    else:
        opcoes = {f"Quarto {formatar_numero_quarto(q['numero'])} • {q['categoria']} • "
                  f"{formatar_moeda(q['diaria'])}/diária": q for q in livres}
        with st.container(border=True):
            col1, col2 = st.columns(2)
            col1.text_input("Nome completo", key="ci_nome")
            col2.text_input("CPF", key="ci_cpf", placeholder="000.000.000-00",
                            max_chars=14, on_change=ao_digitar_cpf)
            col3, col4 = st.columns(2)
            col3.selectbox("Quarto", list(opcoes.keys()), key="ci_quarto")
            col4.number_input("Diárias previstas", min_value=1, max_value=365, step=1, value=1, key="ci_dias")
            st.button("Realizar check-in", type="primary", on_click=realizar_checkin, args=(opcoes,))

    st.subheader("Hóspedes no hotel")
    tabela_hospedagens(hospedagens_com_status("Ativa"))


# =========================================================
# TELA: CONSUMOS EXTRAS
# =========================================================

def tela_consumos():
    cabecalho("room_service", "Consumos extras", "Frigobar, restaurante, lavanderia e outros gastos no quarto.")
    opcoes = opcoes_hospedagens_ativas()
    if not opcoes:
        st.warning("Não há hóspedes no hotel para lançar consumos.")
    else:
        with st.form("form_consumo", clear_on_submit=True, border=True):
            escolha = st.selectbox("Hóspede", list(opcoes.keys()))
            col1, col2 = st.columns([2, 1])
            descricao = col1.text_input("Descrição", placeholder="Ex.: Frigobar", max_chars=60)
            valor = col2.number_input("Valor (R$)", min_value=0.0, max_value=100000.0, step=5.0)
            enviar = st.form_submit_button("Lançar consumo", type="primary")

        if enviar:
            descricao = " ".join(descricao.split())
            erro = "Informe a descrição do consumo." if not descricao else validar_valor(valor, "O valor")
            if erro:
                st.error(erro)
            else:
                hospedagem = opcoes[escolha]
                hospedagem["extras"] = round(hospedagem["extras"] + float(valor), 2)
                if hospedagem["descricao_extras"]:
                    hospedagem["descricao_extras"] += "; " + descricao
                else:
                    hospedagem["descricao_extras"] = descricao
                st.session_state.consumos.append({
                    "hospedagem_id": hospedagem["id"], "quarto": hospedagem["quarto"],
                    "descricao": descricao, "valor": float(valor), "data": agora_texto()
                })
                salvar_tudo()
                avisar(f"{formatar_moeda(valor)} lançado no quarto {formatar_numero_quarto(hospedagem['quarto'])}.")
                st.rerun()

    st.subheader("Últimos consumos")
    dados = [{"Quarto": formatar_numero_quarto(c["quarto"]), "Descrição": c["descricao"],
              "Valor": formatar_moeda(c["valor"]), "Data": c["data"]}
             for c in reversed(st.session_state.consumos)]
    mostrar_tabela(dados, "Nenhum consumo registrado.")


# =========================================================
# TELA: CHECK-OUT
# =========================================================

def tela_checkout():
    cabecalho("logout", "Check-out", "Calcule o valor final e libere o quarto.")
    opcoes = opcoes_hospedagens_ativas()
    if not opcoes:
        st.info("Não há hospedagens para finalizar.")
        return

    col1, col2 = st.columns([2, 1])
    hospedagem = opcoes[col1.selectbox("Hóspede", list(opcoes.keys()))]
    dias_usados = col2.number_input(
        "Diárias utilizadas", min_value=1, max_value=365, step=1, value=max(1, hospedagem["dias"]),
        help=f"Previsto no check-in: {hospedagem['dias']} diária(s)."
    )
    total_diarias, desconto, total = calcular_checkout(
        hospedagem["valor_diaria"], dias_usados, hospedagem["extras"]
    )

    with st.container(border=True):
        st.markdown(f"**{hospedagem['hospede']}** • CPF {mascarar_cpf(hospedagem['cpf'])} • "
                    f"Quarto {formatar_numero_quarto(hospedagem['quarto'])} • Entrada em {hospedagem['data_checkin']}")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(f"Diárias ({dias_usados} × {formatar_moeda(hospedagem['valor_diaria'])})",
                  formatar_moeda(total_diarias))
        c2.metric("Desconto", f"- {formatar_moeda(desconto)}")
        c3.metric("Consumos extras", formatar_moeda(hospedagem["extras"]))
        c4.metric("Total a pagar", formatar_moeda(total))

        consumos = [{"Descrição": c["descricao"], "Valor": formatar_moeda(c["valor"]), "Data": c["data"]}
                    for c in st.session_state.consumos if c["hospedagem_id"] == hospedagem["id"]]
        if consumos:
            with st.expander("Ver consumos deste quarto"):
                mostrar_tabela(consumos)

    if dias_usados > LIMITE_DIARIAS_DESCONTO:
        st.success("Desconto de 10% aplicado nas diárias (mais de 5 diárias).")
    else:
        faltam = LIMITE_DIARIAS_DESCONTO + 1 - dias_usados
        st.info(f"Com mais {faltam} diária(s) o hóspede ganharia 10% de desconto nas diárias.")

    if st.button("Confirmar check-out", type="primary"):
        hospedagem.update({
            "dias": int(dias_usados), "total_diarias": total_diarias, "desconto": desconto,
            "total_pago": total, "status": "Finalizada", "data_checkout": agora_texto()
        })
        quarto = buscar_quarto(hospedagem["quarto"])
        if quarto:
            quarto["status"] = "Livre"   # libera o quarto na hora
        salvar_tudo()
        avisar(f"Check-out concluído: {formatar_moeda(total)} recebido. "
               f"Quarto {formatar_numero_quarto(hospedagem['quarto'])} liberado.")
        st.rerun()


# =========================================================
# TELA: CONSULTA E HISTÓRICO
# =========================================================

def tela_consulta():
    cabecalho("search", "Consulta e histórico", "Pesquise por nome, CPF ou número do quarto.")
    col1, col2 = st.columns([2, 1])
    termo = col1.text_input("Buscar", placeholder="Ex.: Maria, 012.345 ou 05").strip().lower()
    filtro_status = col2.selectbox("Situação", ["Todas", "Ativa", "Finalizada"])
    termo_digitos = somente_digitos(termo)

    resultado = []
    for h in reversed(st.session_state.hospedagens):
        bate_texto = (
            termo in h["hospede"].lower()
            or (len(termo_digitos) >= 3 and termo_digitos in h["cpf"])
            or (termo_digitos != "" and formatar_numero_quarto(termo_digitos) == formatar_numero_quarto(h["quarto"]))
        )
        if bate_texto and filtro_status in ("Todas", h["status"]):
            resultado.append(h)

    st.caption(f"{len(resultado)} hospedagem(ns) encontrada(s)")
    tabela_hospedagens(resultado)


# =========================================================
# TELA: RELATÓRIOS
# =========================================================

def tela_relatorios():
    cabecalho("bar_chart", "Relatórios", "Faturamento e movimento do hotel.")
    r = resumo_hotel()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Receita total", formatar_moeda(r["receita"]), border=True)
    c2.metric("Hospedagens finalizadas", len(r["finalizadas"]), border=True)
    c3.metric("Hospedagens ativas", r["ativas"], border=True)
    c4.metric("Descontos concedidos", formatar_moeda(r["descontos"]), border=True)

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Quartos ocupados", r["ocupados"], border=True)
    c6.metric("Quartos disponíveis", r["livres"], border=True)
    c7.metric("Receita com extras", formatar_moeda(r["receita_extras"]), border=True)
    ticket = r["receita"] / len(r["finalizadas"]) if r["finalizadas"] else 0
    c8.metric("Valor médio por hospedagem", formatar_moeda(ticket), border=True)

    # Soma a receita de cada dia (data do check-out)
    receita_por_dia = {}
    for h in r["finalizadas"]:
        dia = h["data_checkout"][:10] or "Sem data"
        receita_por_dia[dia] = receita_por_dia.get(dia, 0) + h["total_pago"]

    st.subheader("Faturamento por dia")
    if receita_por_dia:
        dias = sorted(receita_por_dia, key=lambda d: d[6:10] + d[3:5] + d[0:2])  # ordena por ano, mês, dia
        st.bar_chart({"Dia": dias, "Receita (R$)": [round(receita_por_dia[d], 2) for d in dias]},
                     x="Dia", y="Receita (R$)", color=COR_DOURADO)
    else:
        st.info("O gráfico aparece depois do primeiro check-out.")

    st.subheader("Receita por categoria de quarto")
    receita_categoria = {categoria: 0.0 for categoria in CATEGORIAS}
    for h in r["finalizadas"]:
        quarto = buscar_quarto(h["quarto"])
        if quarto and quarto["categoria"] in receita_categoria:
            receita_categoria[quarto["categoria"]] += h["total_pago"]
    st.bar_chart({"Categoria": CATEGORIAS, "Receita (R$)": [receita_categoria[c] for c in CATEGORIAS]},
                 x="Categoria", y="Receita (R$)", color=COR_AZUL)


# =========================================================
# TELA: BACKUP
# =========================================================

def tela_backup():
    cabecalho("backup", "Backup", "Guarde uma cópia de segurança dos dados do hotel.")

    with st.container(border=True):
        st.markdown("**Salvar cópia no computador**")
        st.caption(f"Os arquivos são copiados para a pasta `{PASTA_BACKUPS}/`, separados por data e hora.")
        if st.button("Criar backup agora", type="primary"):
            avisar(f"Backup criado em {PASTA_BACKUPS}/{criar_backup()}.")
            st.rerun()

    with st.container(border=True):
        st.markdown("**Baixar os dados**")
        st.caption("Baixa um arquivo .zip com todos os dados, para guardar em pendrive ou nuvem.")
        st.download_button("Baixar .zip", data=gerar_zip_dados(),
                           file_name=f"vela-e-mar_{datetime.now().strftime('%Y-%m-%d')}.zip",
                           mime="application/zip")

    st.subheader("Backups salvos")
    mostrar_tabela([{"Backup": nome} for nome in listar_backups()], "Nenhum backup criado ainda.")


# =========================================================
# PROGRAMA PRINCIPAL
# =========================================================

TELAS = {
    "Painel": tela_painel,
    "Quartos": tela_quartos,
    "Check-in": tela_checkin,
    "Consumos extras": tela_consumos,
    "Check-out": tela_checkout,
    "Consulta e histórico": tela_consulta,
    "Relatórios": tela_relatorios,
    "Backup": tela_backup,
}

carregar_dados()

with st.sidebar:
    if os.path.exists(ARQUIVO_LOGO):
        st.image(ARQUIVO_LOGO, width="stretch")
    else:
        st.title("Vela e Mar Hotel")
    pagina = st.radio("Menu", list(TELAS.keys()), label_visibility="collapsed")
    st.divider()
    r = resumo_hotel()
    st.markdown(f"**{r['ocupados']}** de **{r['total']}** quartos ocupados")
    st.progress(r["taxa"] / 100)

mostrar_aviso()
TELAS[pagina]()
