from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
import copy
import streamlit as st


TEAM_SIZE = 5
PLAYERS_PER_GAME = TEAM_SIZE * 2
MAX_PREVIEW_GAMES = 12


@dataclass
class Athlete:
    nome: str
    ordem_chegada: int
    ativo: bool = True
    partidas_jogadas: int = 0
    partidas_fora: int = 0

    def chave_ordem(self) -> Tuple[int, str]:
        return (self.ordem_chegada, self.nome.lower())


@dataclass
class Team:
    jogadores: List[str] = field(default_factory=list)

    def as_tuple(self) -> Tuple[str, ...]:
        return tuple(self.jogadores)


@dataclass
class Game:
    numero: int
    equipe_a: Team
    equipe_b: Team
    vencedor: Optional[str] = None
    observacao: str = ""
    fila_espera: List[str] = field(default_factory=list)

    def formatar(
        self,
        atletas_estado: List[Athlete],
        formatador_nome
    ) -> str:
        equipe_a_fmt = ", ".join(
            formatador_nome(nome, atletas_estado)
            for nome in self.equipe_a.jogadores
        )

        equipe_b_fmt = ", ".join(
            formatador_nome(nome, atletas_estado)
            for nome in self.equipe_b.jogadores
        )

        texto = [
            f"Jogo {self.numero}",
            f"Equipe A: {equipe_a_fmt}",
            f"Equipe B: {equipe_b_fmt}",
        ]

        if self.fila_espera:
            fila_fmt = ", ".join(formatador_nome(nome, atletas_estado) for nome in self.fila_espera)
            texto.append(f"Fila de espera: {fila_fmt}")
        else:
            texto.append("Fila de espera: ninguém")

        if self.vencedor:
            texto.append(f"Vencedor: Equipe {self.vencedor}")

        if self.observacao:
            texto.append(f"Obs.: {self.observacao}")

        return "\n".join(texto)


class BateBolaManager:
    def __init__(self, atletas: Optional[List[Dict]] = None, resultados: Optional[Dict[int, str]] = None):
        self.atletas: List[Athlete] = []
        self.resultados: Dict[int, str] = resultados.copy() if resultados else {}

        if atletas:
            for item in atletas:
                self.atletas.append(
                    Athlete(
                        nome=item["nome"],
                        ordem_chegada=item["ordem_chegada"],
                        ativo=item.get("ativo", True),
                        partidas_jogadas=item.get("partidas_jogadas", 0),
                        partidas_fora=item.get("partidas_fora", 0),
                    )
                )

        self._normalizar_ordem()

    def exportar_estado(self) -> List[Dict]:
        return [
            {
                "nome": a.nome,
                "ordem_chegada": a.ordem_chegada,
                "ativo": a.ativo,
                "partidas_jogadas": a.partidas_jogadas,
                "partidas_fora": a.partidas_fora,
            }
            for a in self.atletas
        ]

    def _normalizar_ordem(self) -> None:
        self.atletas.sort(key=lambda a: a.ordem_chegada)
        for i, atleta in enumerate(self.atletas, start=1):
            atleta.ordem_chegada = i

    def adicionar_atleta(self, nome: str) -> None:
        if self._buscar_atleta(nome):
            raise ValueError(f"Já existe um atleta com o nome: {nome}")
        nova_ordem = len(self.atletas) + 1
        self.atletas.append(Athlete(nome=nome, ordem_chegada=nova_ordem, ativo=True))

    def remover_atleta(self, nome: str) -> None:
        atleta = self._buscar_atleta(nome)
        if atleta:
            atleta.ativo = False
        else:
            raise ValueError(f"Atleta não encontrado: {nome}")

    def reativar_atleta(self, nome: str) -> None:
        atleta = self._buscar_atleta(nome)
        if atleta:
            atleta.ativo = True
        else:
            raise ValueError(f"Atleta não encontrado: {nome}")

    def mudar_ordem(self, nome: str, nova_ordem: int) -> None:
        atleta = self._buscar_atleta(nome)
        if not atleta:
            raise ValueError(f"Atleta não encontrado: {nome}")

        nova_ordem = max(1, min(nova_ordem, len(self.atletas)))
        self.atletas.sort(key=lambda a: a.ordem_chegada)

        self.atletas.remove(atleta)
        self.atletas.insert(nova_ordem - 1, atleta)
        self._normalizar_ordem()

    def registrar_resultado(self, numero_jogo: int, vencedor: str) -> None:
        vencedor = vencedor.upper().strip()
        if vencedor not in {"A", "B"}:
            raise ValueError("O vencedor deve ser 'A' ou 'B'.")
        self.resultados[numero_jogo] = vencedor

    def limpar_resultado(self, numero_jogo: int) -> None:
        self.resultados.pop(numero_jogo, None)

    def _buscar_atleta(self, nome: str) -> Optional[Athlete]:
        nome_lower = nome.strip().lower()
        for atleta in self.atletas:
            if atleta.nome.strip().lower() == nome_lower:
                return atleta
        return None

    def _formatar_nome_com_partidas(self, nome: str, atletas_estado: List[Athlete]) -> str:
        atleta = next((a for a in atletas_estado if a.nome == nome), None)
        if atleta:
            return f"{atleta.nome} ({atleta.partidas_jogadas}x | fora {atleta.partidas_fora}x)"
        return nome

    def _ativos_ordenados_chegada(self, atletas_estado: List[Athlete]) -> List[Athlete]:
        return sorted(
            [a for a in atletas_estado if a.ativo],
            key=lambda a: a.ordem_chegada
        )

    def _contar_ativos_fora(self, atletas_estado: List[Athlete], em_quadra: set[str]) -> int:
        return sum(1 for a in atletas_estado if a.ativo and a.nome not in em_quadra)

    def _nomes_ativos_fora(self, atletas_estado: List[Athlete], em_quadra: set[str]) -> List[str]:
        return [
            a.nome
            for a in self._ativos_ordenados_chegada(atletas_estado)
            if a.nome not in em_quadra
        ]

    def _fila_espera_rotativa(
        self,
        atletas_estado: List[Athlete],
        em_quadra: set[str],
        fila_idx: int
    ) -> List[str]:
        ativos = self._ativos_ordenados_chegada(atletas_estado)
        nomes_todos = [a.nome for a in ativos]

        if not nomes_todos:
            return []

        total = len(nomes_todos)
        inicio = fila_idx % total
        fila = []
        visitados = 0
        idx = inicio

        while visitados < total:
            nome = nomes_todos[idx]
            if nome not in em_quadra and nome not in fila:
                fila.append(nome)
            idx = (idx + 1) % total
            visitados += 1

        return fila

    def _incrementar_partidas(self, atletas_estado: List[Athlete], nomes_jogadores: List[str]) -> None:
        for nome in nomes_jogadores:
            atleta = next((a for a in atletas_estado if a.nome == nome and a.ativo), None)
            if atleta:
                atleta.partidas_jogadas += 1

    def _incrementar_partidas_fora(self, atletas_estado: List[Athlete], nomes_fora: List[str]) -> None:
        for nome in nomes_fora:
            atleta = next((a for a in atletas_estado if a.nome == nome and a.ativo), None)
            if atleta:
                atleta.partidas_fora += 1

    def _team_from_names(self, nomes: List[str]) -> Team:
        return Team(jogadores=list(nomes))

    def _selecionar_time_por_fila(
        self,
        atletas_estado: List[Athlete],
        fila_idx: int,
        excluir: Optional[set[str]] = None
    ) -> Tuple[Team, int]:
        excluir = excluir or set()
        ativos = self._ativos_ordenados_chegada(atletas_estado)

        if len(ativos) < TEAM_SIZE:
            return Team([]), fila_idx

        nomes_ativos = [a.nome for a in ativos]
        total_ativos = len(nomes_ativos)
        pode_repetir_no_jogo = total_ativos < PLAYERS_PER_GAME

        escolhidos: List[str] = []
        usados_no_time: set[str] = set()
        visitados = 0
        idx = fila_idx % total_ativos if total_ativos > 0 else 0

        while visitados < total_ativos and len(escolhidos) < TEAM_SIZE:
            nome = nomes_ativos[idx]
            if nome not in usados_no_time and (pode_repetir_no_jogo or nome not in excluir):
                escolhidos.append(nome)
                usados_no_time.add(nome)

            idx = (idx + 1) % total_ativos
            visitados += 1

        visitados = 0
        while visitados < total_ativos and len(escolhidos) < TEAM_SIZE:
            nome = nomes_ativos[idx]
            if nome not in usados_no_time:
                escolhidos.append(nome)
                usados_no_time.add(nome)

            idx = (idx + 1) % total_ativos
            visitados += 1

        return Team(escolhidos), idx

    def gerar_previa_jogos(self, max_jogos: int = MAX_PREVIEW_GAMES) -> Tuple[List[Game], List[Athlete]]:
        atletas_estado = copy.deepcopy(self.atletas)
        jogos: List[Game] = []

        ativos = self._ativos_ordenados_chegada(atletas_estado)
        if len(ativos) < TEAM_SIZE:
            return [], atletas_estado

        equipe_a = Team([a.nome for a in ativos[:TEAM_SIZE]])

        excluir_b = set(equipe_a.jogadores) if len(ativos) >= PLAYERS_PER_GAME else set()
        fila_idx = TEAM_SIZE
        equipe_b, fila_idx = self._selecionar_time_por_fila(
            atletas_estado=atletas_estado,
            fila_idx=fila_idx,
            excluir=excluir_b
        )

        ultimo_vencedor: Optional[Tuple[str, ...]] = None
        sequencia_vitorias = 0

        for numero_jogo in range(1, max_jogos + 1):
            observacoes = []

            if numero_jogo == 1:
                total_ativos = len(self._ativos_ordenados_chegada(atletas_estado))
                if total_ativos == 10:
                    observacoes.append("Primeiro racha: jogo até 20 pontos.")
                elif total_ativos > 10:
                    observacoes.append("Primeiro racha: 15 minutos; empate decide na primeira cesta.")
                #observacoes.append("Horário oficial de início: 09:00.")
                observacoes.append("Sem lances livres.")

            jogadores_em_quadra = set(equipe_a.jogadores + equipe_b.jogadores)
            fila_espera = self._fila_espera_rotativa(
                atletas_estado=atletas_estado,
                em_quadra=jogadores_em_quadra,
                fila_idx=fila_idx
            )

            jogo = Game(
                numero=numero_jogo,
                equipe_a=equipe_a,
                equipe_b=equipe_b,
                observacao=" ".join(observacoes),
                fila_espera=fila_espera
            )

            if len(jogo.equipe_a.jogadores) < TEAM_SIZE or len(jogo.equipe_b.jogadores) < TEAM_SIZE:
                jogo.observacao = (
                    (jogo.observacao + " " if jogo.observacao else "")
                    + "Atletas insuficientes para formar duas equipes completas."
                )
                jogos.append(jogo)
                break

            vencedor_registrado = self.resultados.get(numero_jogo)
            if vencedor_registrado:
                jogo.vencedor = vencedor_registrado
                self._incrementar_partidas(atletas_estado, list(jogadores_em_quadra))

                nomes_fora = self._nomes_ativos_fora(atletas_estado, jogadores_em_quadra)
                self._incrementar_partidas_fora(atletas_estado, nomes_fora)

            jogos.append(jogo)

            if not vencedor_registrado:
                break

            time_vencedor = jogo.equipe_a if vencedor_registrado == "A" else jogo.equipe_b
            vencedor_tuple = time_vencedor.as_tuple()

            if ultimo_vencedor == vencedor_tuple:
                sequencia_vitorias += 1
            else:
                sequencia_vitorias = 1
                ultimo_vencedor = vencedor_tuple

            if numero_jogo == max_jogos:
                break

            atletas_fora = self._contar_ativos_fora(atletas_estado, jogadores_em_quadra)

            if sequencia_vitorias >= 2:
                if atletas_fora >= 7:
                    nova_equipe_a, fila_idx = self._selecionar_time_por_fila(
                        atletas_estado=atletas_estado,
                        fila_idx=fila_idx,
                        excluir=set()
                    )
                    excluir_b = (
                        set(nova_equipe_a.jogadores)
                        if len(self._ativos_ordenados_chegada(atletas_estado)) >= PLAYERS_PER_GAME
                        else set()
                    )
                    nova_equipe_b, fila_idx = self._selecionar_time_por_fila(
                        atletas_estado=atletas_estado,
                        fila_idx=fila_idx,
                        excluir=excluir_b
                    )

                    equipe_a = nova_equipe_a
                    equipe_b = nova_equipe_b
                    ultimo_vencedor = None
                    sequencia_vitorias = 0
                else:
                    excluir_desafiante = (
                        set(time_vencedor.jogadores)
                        if len(self._ativos_ordenados_chegada(atletas_estado)) >= PLAYERS_PER_GAME
                        else set()
                    )
                    nova_desafiante, fila_idx = self._selecionar_time_por_fila(
                        atletas_estado=atletas_estado,
                        fila_idx=fila_idx,
                        excluir=excluir_desafiante
                    )

                    equipe_a = self._team_from_names(time_vencedor.jogadores)
                    equipe_b = nova_desafiante
            else:
                excluir_desafiante = (
                    set(time_vencedor.jogadores)
                    if len(self._ativos_ordenados_chegada(atletas_estado)) >= PLAYERS_PER_GAME
                    else set()
                )
                nova_desafiante, fila_idx = self._selecionar_time_por_fila(
                    atletas_estado=atletas_estado,
                    fila_idx=fila_idx,
                    excluir=excluir_desafiante
                )

                equipe_a = self._team_from_names(time_vencedor.jogadores)
                equipe_b = nova_desafiante

        return jogos, atletas_estado


def inicializar_estado() -> None:
    if "atletas" not in st.session_state:
        st.session_state.atletas = [
            {"nome": "Camacho", "ordem_chegada": 1},
            {"nome": "Gaúcho", "ordem_chegada": 2},
            {"nome": "Eliel", "ordem_chegada": 3},
            {"nome": "Juarez", "ordem_chegada": 4},
            {"nome": "Tonhão", "ordem_chegada": 5},
            {"nome": "Beto", "ordem_chegada": 6},
            {"nome": "Nando", "ordem_chegada": 7},
            {"nome": "Léo", "ordem_chegada": 8},
            {"nome": "Rafa", "ordem_chegada": 9},
            {"nome": "Duda", "ordem_chegada": 10},
            {"nome": "Marcos", "ordem_chegada": 11},
            {"nome": "Juninho", "ordem_chegada": 12},
            {"nome": "Paulinho", "ordem_chegada": 13},
            {"nome": "Cebola", "ordem_chegada": 14},
            {"nome": "Xande", "ordem_chegada": 15},
            {"nome": "Bruno", "ordem_chegada": 16},
            {"nome": "Zeca", "ordem_chegada": 17},
            {"nome": "Mario", "ordem_chegada": 18},
            {"nome": "Alex", "ordem_chegada": 19},
            {"nome": "China", "ordem_chegada": 20},
        ]

    if "resultados" not in st.session_state:
        st.session_state.resultados = {}


def obter_manager() -> BateBolaManager:
    return BateBolaManager(
        atletas=st.session_state.atletas,
        resultados=st.session_state.resultados
    )


def salvar_manager(manager: BateBolaManager) -> None:
    st.session_state.atletas = manager.exportar_estado()
    st.session_state.resultados = manager.resultados.copy()


def tabela_atletas(atletas: List[Athlete]) -> List[Dict]:
    return [
        {
            "Ordem": a.ordem_chegada,
            "Nome": a.nome,
            "Ativo": "Sim" if a.ativo else "Não",
            "Partidas jogadas": a.partidas_jogadas,
            "Partidas fora": a.partidas_fora,
        }
        for a in sorted(atletas, key=lambda x: x.ordem_chegada)
    ]


def main() -> None:
    st.set_page_config(page_title="Bate-Bola de Basquete", layout="wide")
    inicializar_estado()

    st.title("Bate-Bola de Basquete")
    st.caption("Gerenciador de atletas, ordem de chegada e prévia de jogos")

    manager = obter_manager()

    with st.sidebar:
        st.header("Adicionar atleta")
        with st.form("form_adicionar"):
            nome_novo = st.text_input("Nome do atleta")
            submitted_add = st.form_submit_button("Adicionar")
            if submitted_add:
                try:
                    nome_novo = nome_novo.strip()
                    if not nome_novo:
                        st.error("Informe um nome válido.")
                    else:
                        manager.adicionar_atleta(nome_novo)
                        salvar_manager(manager)
                        st.success("Atleta adicionado com sucesso.")
                        st.rerun()
                except Exception as e:
                    st.error(str(e))

        st.header("Prévia")
        max_jogos = st.number_input(
            "Quantidade de jogos para prever",
            min_value=1,
            max_value=50,
            value=MAX_PREVIEW_GAMES,
            step=1
        )

    tab1, tab2, tab3, tab4 = st.tabs([
        "Atletas",
        "Ordem e status",
        "Resultados",
        "Próximos jogos"
    ])

    with tab1:
        st.subheader("Lista de atletas")
        if manager.atletas:
            st.dataframe(tabela_atletas(manager.atletas), use_container_width=True)
        else:
            st.info("Nenhum atleta cadastrado ainda.")

    with tab2:
        col1, col2 = st.columns(2)

        with col1:
            st.subheader("Ativar ou desativar atleta")
            nomes = [a.nome for a in sorted(manager.atletas, key=lambda x: x.ordem_chegada)]
            if nomes:
                atleta_status = st.selectbox("Selecione o atleta", nomes, key="status_atleta")
                acao_status = st.radio(
                    "Ação",
                    ["Desativar", "Reativar"],
                    horizontal=True,
                    key="acao_status"
                )
                if st.button("Aplicar status"):
                    try:
                        if acao_status == "Desativar":
                            manager.remover_atleta(atleta_status)
                        else:
                            manager.reativar_atleta(atleta_status)
                        salvar_manager(manager)
                        st.success("Status atualizado com sucesso.")
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))
            else:
                st.info("Cadastre atletas para alterar o status.")

        with col2:
            st.subheader("Mudar ordem de chegada")
            nomes_ordem = [a.nome for a in sorted(manager.atletas, key=lambda x: x.ordem_chegada)]
            if nomes_ordem:
                atleta_ordem = st.selectbox("Atleta", nomes_ordem, key="ordem_atleta")
                nova_ordem = st.number_input(
                    "Nova posição",
                    min_value=1,
                    max_value=max(1, len(nomes_ordem)),
                    value=1,
                    step=1
                )
                if st.button("Atualizar ordem"):
                    try:
                        manager.mudar_ordem(atleta_ordem, int(nova_ordem))
                        salvar_manager(manager)
                        st.success("Ordem atualizada com sucesso.")
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))
            else:
                st.info("Cadastre atletas para reorganizar a fila.")

    with tab3:
        st.subheader("Registrar resultado")
        jogos_previstos, _ = manager.gerar_previa_jogos(max_jogos=int(max_jogos))

        if jogos_previstos:
            numeros_jogos = [j.numero for j in jogos_previstos]
            numero_jogo = st.selectbox("Número do jogo", numeros_jogos)
            vencedor = st.radio("Vencedor", ["A", "B"], horizontal=True)

            colr1, colr2 = st.columns(2)

            with colr1:
                if st.button("Salvar resultado"):
                    try:
                        manager.registrar_resultado(int(numero_jogo), vencedor)
                        salvar_manager(manager)
                        st.success("Resultado registrado com sucesso.")
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))

            with colr2:
                if st.button("Limpar resultado"):
                    try:
                        manager.limpar_resultado(int(numero_jogo))
                        salvar_manager(manager)
                        st.success("Resultado removido com sucesso.")
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))

            if manager.resultados:
                st.markdown("### Resultados salvos")
                resultados_ordenados = [
                    {"Jogo": k, "Vencedor": v}
                    for k, v in sorted(manager.resultados.items())
                ]
                st.dataframe(resultados_ordenados, use_container_width=True)
            else:
                st.info("Nenhum resultado registrado ainda.")
        else:
            st.info("Ainda não há jogos suficientes para registrar resultados.")

    with tab4:
        st.subheader("Próximos jogos")
        jogos, atletas_estado = manager.gerar_previa_jogos(max_jogos=int(max_jogos))

        if not jogos:
            st.warning("Ainda não há atletas suficientes para formar o primeiro jogo.")
        else:
            st.markdown("### Estado atualizado dos atletas")
            st.dataframe(tabela_atletas(atletas_estado), use_container_width=True)

            st.markdown("### Prévia dos jogos")
            for jogo in jogos:
                with st.expander(f"Jogo {jogo.numero}", expanded=(jogo.numero == 1)):
                    st.text(jogo.formatar(atletas_estado, manager._formatar_nome_com_partidas))

    st.divider()
    st.subheader("Persistência")
    st.write("Os dados ficam salvos enquanto a sessão do navegador estiver ativa.")

    if st.button("Resetar tudo"):
        st.session_state.atletas = []
        st.session_state.resultados = {}
        st.success("Dados resetados com sucesso.")
        st.rerun()


if __name__ == "__main__":
    main()