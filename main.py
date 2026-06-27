"""Módulo principal que orquestra a busca de ônibus e cálculo de rotas rodoviárias.

Filtra apenas os veículos que estão ativamente se aproximando do ponto alvo.
"""

import argparse
import datetime
import math
from collections.abc import Iterator
from typing import Final

# Importação dos módulos customizados
import gps_onibus_rio
import roteamento_osrm

# Configurações Padrão (Defaults)
DEFAULT_LATITUDE: Final[float] = -22.899668   # Ex: Centro do Rio de Janeiro
DEFAULT_LONGITUDE: Final[float] = -43.179019  # Ex: Centro do Rio de Janeiro
DEFAULT_LINHAS: Final[list[str]] = ["323", "327", "397"]

# Aumentamos para 10 minutos para garantir que coletamos mais de um ponto por ônibus
INTERVALO_BUSCA_SEGUNDOS: Final[int] = 600     


def calcular_haversine(coord1: tuple[float, float], coord2: tuple[float, float]) -> float:
    """Calcula a distância em linha reta (em metros) entre duas coordenadas geográficas.
    
    Usado como uma alternativa rápida para verificar se a tendência é de aproximação.
    """
    lat1, lon1 = math.radians(coord1[0]), math.radians(coord1[1])
    lat2, lon2 = math.radians(coord2[0]), math.radians(coord2[1])
    
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    
    a = math.sin(dlat / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2)**2
    c = 2 * math.asin(math.sqrt(a))
    
    raio_terra_metros = 6371000
    return c * raio_terra_metros


def extrair_extremos_por_veiculo(
    iterador_onibus: Iterator[gps_onibus_rio.Onibus]
) -> dict[str, dict[str, gps_onibus_rio.Onibus]]:
    """Agrupa os registros rastreando a posição mais ANTIGA e a mais RECENTE de cada veículo.

    Returns:
        dict[str, dict[str, Onibus]]: Estrutura contendo:
            { "B10014": {"antigo": Onibus, "recente": Onibus} }
    """
    historico_veiculos: dict[str, dict[str, gps_onibus_rio.Onibus]] = {}
    
    for onibus in iterador_onibus:
        ordem = onibus.ordem
        
        if ordem not in historico_veiculos:
            historico_veiculos[ordem] = {"antigo": onibus, "recente": onibus}
            continue
            
        # Atualiza o registro mais recente se o timestamp for maior
        if onibus.datahora > historico_veiculos[ordem]["recente"].datahora:
            historico_veiculos[ordem]["recente"] = onibus
            
        # Atualiza o registro mais antigo se o timestamp for menor
        if onibus.datahora < historico_veiculos[ordem]["antigo"].datahora:
            historico_veiculos[ordem]["antigo"] = onibus
            
    return historico_veiculos


def filtrar_onibus_se_aproximando(
    historico_veiculos: dict[str, dict[str, gps_onibus_rio.Onibus]], 
    ponto_destino: tuple[float, float]
) -> list[gps_onibus_rio.Onibus]:
    """Filtra apenas os ônibus cuja distância em linha reta para o destino diminuiu com o tempo."""
    onibus_validos: list[gps_onibus_rio.Onibus] = []
    
    for ordem, extremos in historico_veiculos.items():
        recente = extremos["recente"]
        antigo = extremos["antigo"]
        
        # Se só temos um único ponto desse ônibus na janela de tempo, não há como calcular vetor.
        # Por segurança, vamos considerá-lo na lista (ou você pode ignorar tirando a linha abaixo)
        if recente.datahora == antigo.datahora:
            onibus_validos.append(recente)
            continue
            
        # Calcula a distância em linha reta para o passado e para o presente
        dist_passada = calcular_haversine((antigo.latitude, antigo.longitude), ponto_destino)
        dist_atual = calcular_haversine((recente.latitude, recente.longitude), ponto_destino)
        
        # Se a distância atual é MENOR que a passada, ele está se aproximando do ponto
        if dist_atual < dist_passada:
            onibus_validos.append(recente)
            
    return onibus_validos


def processar_distancias_onibus(ponto_destino: tuple[float, float], linhas: list[str]) -> None:
    """Busca ônibus ativos, filtra os que estão vindo em direção ao ponto e exibe as rotas."""
    agora: datetime.datetime = datetime.datetime.now()
    inicio_janela: datetime.datetime = agora - datetime.timedelta(seconds=INTERVALO_BUSCA_SEGUNDOS)
    
    print(f"1. Coletando dados das linhas {linhas} (Janela de {INTERVALO_BUSCA_SEGUNDOS//60} min para cálculo de direção)...")
    iterador_bruto: Iterator[gps_onibus_rio.Onibus] = gps_onibus_rio.obter_onibus_por_linhas_e_periodo(
        data_inicial=inicio_janela,
        data_final=agora,
        linhas=set(linhas)
    )
    
    # Processa o histórico de posições
    historico: dict[str, dict[str, gps_onibus_rio.Onibus]] = extrair_extremos_por_veiculo(iterador_bruto)
    
    # Aplica o filtro de aproximação cinemática
    onibus_vindo: list[gps_onibus_rio.Onibus] = filtrar_onibus_se_aproximando(historico, ponto_destino)
    
    if not onibus_vindo:
        print("Nenhum ônibus vindo em direção a este ponto foi detectado no momento.")
        return

    print(f"-> {len(onibus_vindo)} veículo(s) identificados vindo em sua direção. Calculando trajeto...")
    print("\n" + "="*70)
    print(f"{'LINHA':<7} | {'VEÍCULO':<8} | {'VELOCIDADE':<10} | {'DISTÂNCIA RODOV.'} | {'TEMPO EST.'}")
    print("="*70)

    for onibus in onibus_vindo:
        coordenada_onibus: tuple[float, float] = (onibus.latitude, onibus.longitude)
        
        distancia_metros, duracao_segundos = roteamento_osrm.calcular_rota_entre_coordenadas(
            origem=coordenada_onibus,
            destino=ponto_destino
        )
        
        if distancia_metros is not None and duracao_segundos is not None:
            txt_distancia = f"{distancia_metros / 1000:.2f} km"
            txt_tempo = f"{duracao_segundos / 60:.0f} min"
        else:
            txt_distancia = "Erro API"
            txt_tempo = "N/A"

        print(
            f"{onibus.linha:<7} | "
            f"{onibus.ordem:<8} | "
            f"{onibus.velocidade:<4} km/h | "
            f"{txt_distancia:<15} | "
            f"{txt_tempo}"
        )
    print("="*70)


def main() -> None:
    """Faz o parsing dos argumentos de terminal ou utiliza os valores padrão."""
    parser = argparse.ArgumentParser(
        description="Filtra e calcula a distância rodoviária de ônibus vindo em direção ao seu ponto."
    )
    parser.add_argument("--lat", type=float, default=DEFAULT_LATITUDE)
    parser.add_argument("--lon", type=float, default=DEFAULT_LONGITUDE)
    parser.add_argument("--linhas", type=str, nargs="+", default=DEFAULT_LINHAS)

    args = parser.parse_args()
    
    # REMOVIDA A LINHA main(args) QUE ESTAVA CAUSANDO O ERRO AQUI

    ponto_alvo: tuple[float, float] = (args.lat, args.lon)
    print(f"Ponto Alvo -> Latitude: {args.lat} | Longitude: {args.lon}")
    processar_distancias_onibus(ponto_destino=ponto_alvo, linhas=args.linhas)


if __name__ == "__main__":
    main()