import requests
from typing import Any, Final

# Configuração de constante para o endpoint da API
OSRM_ROUTE_URL: Final[str] = "http://router.project-osrm.org/route/v1/driving/"


def requisita_OSRM_API(lon1: float, lat1: float, lon2: float, lat2: float) -> dict[str, Any] | None:
    """Consome a API pública do OSRM para obter dados de roteamento entre dois pontos.

    Args:
        lon1 (float): Longitude do ponto de partida.
        lat1 (float): Latitude do ponto de partida.
        lon2 (float): Longitude do ponto de destino.
        lat2 (float): Latitude do ponto de destino.

    Returns:
        dict[str, Any] | None: O dicionário JSON retornado pela API se a requisição 
            for bem-sucedida e o código for 'Ok'. Retorna None em caso de falhas de 
            conexão, decodificação ou erro reportado pela API.
    """
    url: str = f"{OSRM_ROUTE_URL}{lon1},{lat1};{lon2},{lat2}"
    params: dict[str, str] = {'overview': 'false', 'geometries': 'polyline'}
    
    try:
        response: requests.Response = requests.get(url, params=params)
        response.raise_for_status()
        data: dict[str, Any] = response.json()
        
    except requests.exceptions.RequestException as e:
        print(f"Erro de conexão no OSRM: {e}")
        return None
        
    except requests.exceptions.JSONDecodeError as e:
        print(f"Erro de JSON no OSRM: {e}")
        return None

    if data is None or data.get('code') != 'Ok':
        codigo_de_erro: str = str(data.get('code')) if data else "Sem resposta da API"
        print(f"Erro na API do OSRM: {codigo_de_erro}")
        return None

    return data


def obter_distancia_e_duracao_da_viagem(data: dict[str, Any]) -> tuple[float, float]:
    """Extrai a distância em metros e o tempo da viagem em segundos a partir dos dados do OSRM.

    Args:
        data (dict[str, Any]): Dicionário contendo a resposta JSON estruturada da API do OSRM.

    Returns:
        tuple[float, float]: Uma tupla contendo:
            - distancia_metros (float): Distância total do trajeto rodoviário em metros.
            - duracao_segundos (float): Tempo estimado da viagem em segundos.
            
    Raises:
        KeyError: Se a estrutura esperada do dicionário ('routes') não for encontrada.
        IndexError: Se a lista de rotas estiver vazia.
    """ 
    # A rota principal estará sempre no primeiro elemento da lista 'routes'
    rotas: list[dict[str, Any]] = data['routes']
    rota_principal: dict[str, Any] = rotas[0]
    
    distancia_metros: float = float(rota_principal['distance'])
    duracao_segundos: float = float(rota_principal['duration'])
    
    return distancia_metros, duracao_segundos


def calcular_rota_entre_coordenadas(
    origem: tuple[float, float], 
    destino: tuple[float, float]
) -> tuple[float, float] | tuple[None, None]:
    """Interface de alto nível para calcular a rota entre duas coordenadas tradicionais (Lat, Lon).

    Esta é a principal função a ser importada e utilizada por módulos externos.

    Args:
        origem (tuple[float, float]): Tupla contendo (latitude, longitude) do ponto inicial.
        destino (tuple[float, float]): Tupla contendo (latitude, longitude) do ponto final.

    Returns:
        tuple[float, float] | tuple[None, None]: Uma tupla contendo (distancia_metros, duracao_segundos)
            ou (None, None) caso ocorra alguma falha na comunicação com a API.
    """
    # Inverte para o formato obrigatório do OSRM: longitude, latitude
    lon1, lat1 = origem[1], origem[0]
    lon2, lat2 = destino[1], destino[0]

    data: dict[str, Any] | None = requisita_OSRM_API(lon1=lon1, lat1=lat1, lon2=lon2, lat2=lat2)

    if data is not None:
        return obter_distancia_e_duracao_da_viagem(data)
    
    return None, None


def print_resultado(distancia: float, duracao: float) -> None:
    """Formata e exibe no console os resultados de distância (em km) e tempo (em minutos).

    Args:
        distancia (float): Distância da viagem em metros.
        duracao (float): Duração da viagem em segundos.
    """
    distancia_km: float = distancia / 1000
    duracao_minutos: float = duracao / 60
    
    print("\n--- Resultado ---")
    print(f"Distância Rodoviária: {distancia_km:.2f} km")
    print(f"Tempo estimado de viagem: {duracao_minutos:.0f} minutos")


def main() -> None:
    """Orquestra o fluxo de teste local deste módulo."""
    # Coordenadas de teste: Realengo para o Centro do Rio de Janeiro
    coordenada_origem: tuple[float, float] = (-22.884237, -43.493530) 
    coordenada_destino: tuple[float, float] = (-22.899668, -43.179019)
    
    print("Calculando rota rodoviária de teste...")
    distancia, duracao = calcular_rota_entre_coordenadas(coordenada_origem, coordenada_destino)

    if distancia is not None and duracao is not None:
        print_resultado(distancia, duracao)
    else:
        print("Não foi possível calcular a rota devido a um erro na requisição.")


# --- Exemplo de Uso Local ---
if __name__ == "__main__":
    main()