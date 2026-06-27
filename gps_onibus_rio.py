import dataclasses
from collections.abc import Container, Iterator
import datetime
from typing import Any, Final
import requests

# Constante para o endpoint da API de Mobilidade do Rio
URL_ONIBUS_RIO_GPS: Final[str] = (
    "https://dados.mobilidade.rio/gps/sppo?dataInicial={data_inicial}&dataFinal={data_final}"
)


@dataclasses.dataclass
class Onibus:
    """Representação fortemente tipada dos dados de telemetria de um ônibus."""
    datahora: str
    datahoraenvio: str
    datahoraservidor: str
    linha: str
    ordem: str
    latitude: float
    longitude: float
    velocidade: float

    @classmethod
    def de_api_dict(cls, dados: dict[str, Any]) -> "Onibus":
        """Factory método para criar uma instância de Onibus tratando os tipos da API.

        Corrige strings de latitude, longitude e velocidade que utilizam vírgula 
        como separador decimal para evitar quebras na conversão para float.
        """
        lat_str: str = str(dados.get("latitude", "0.0")).replace(",", ".")
        lon_str: str = str(dados.get("longitude", "0.0")).replace(",", ".")
        vel_str: str = str(dados.get("velocidade", "0.0")).replace(",", ".")

        return cls(
            datahora=str(dados.get("datahora", "")),
            datahoraenvio=str(dados.get("datahoraenvio", "")),
            datahoraservidor=str(dados.get("datahoraservidor", "")),
            linha=str(dados.get("linha", "")).strip(),
            ordem=str(dados.get("ordem", "")),
            latitude=float(lat_str or 0.0),
            longitude=float(lon_str or 0.0),
            velocidade=float(vel_str or 0.0),
        )


def format_datetime(date: datetime.datetime) -> str:
    """Formata um objeto datetime para o padrão de string exigido pela API do Rio Mobilidade.

    Args:
        date (datetime.datetime): O objeto de data e hora a ser formatado.

    Returns:
        str: A string formatada no padrão "ANO-MES-DIA+HORA:MINUTO:SEGUNDO".
    """
    return date.strftime("%Y-%m-%d+%H:%M:%S")


def requisita_dados_gps_onibus(data_inicial: datetime.datetime, data_final: datetime.datetime) -> list[dict[str, Any]]:
    """Busca o histórico de dados de GPS dos ônibus na API dentro do intervalo fornecido.

    Args:
        data_inicial (datetime.datetime): Data e hora do início do intervalo de busca.
        data_final (datetime.datetime): Data e hora do fim do intervalo de busca.

    Returns:
        list[dict[str, Any]]: Uma lista de dicionários com a telemetria bruta.
    """
    str_inicio: str = format_datetime(data_inicial)
    str_fim: str = format_datetime(data_final)
    
    url: str = URL_ONIBUS_RIO_GPS.format(data_inicial=str_inicio, data_final=str_fim)
    
    try:
        response: requests.Response = requests.get(url)
        response.raise_for_status()
        
        data: Any = response.json()
        
        if isinstance(data, list):
            return data
        elif isinstance(data, dict) and "data" in data:
            return data["data"]
        return []
        
    except (requests.exceptions.RequestException, ValueError) as e:
        print(f"Erro ao obter dados da API de ônibus: {e}")
        return []


def filtra_linha_de_onibus(data: list[dict[str, Any]], linhas: Container[str]) -> Iterator[Onibus]:
    """Filtra uma lista de dados de ônibus, gerando um iterador mapeado para a Dataclass Onibus.

    Args:
        data (list[dict[str, Any]]): Lista de dicionários contendo os dados brutos.
        linhas (Container[str]): Container com as linhas desejadas.

    Yields:
        Iterator[Onibus]: Um iterador de objetos Onibus validados e tipados.
    """
    for onibus_raw in data:
        linha: str = str(onibus_raw.get("linha", "")).strip()
        
        if linha in linhas:
            try:
                yield Onibus.de_api_dict(onibus_raw)
            except (ValueError, TypeError) as e:
                print(f"Erro ao converter dados do ônibus {onibus_raw.get('ordem')}: {e}")


def obter_onibus_por_linhas_e_periodo(
    data_inicial: datetime.datetime, 
    data_final: datetime.datetime, 
    linhas: Container[str]
) -> Iterator[Onibus]:
    """Função de fachada que orquestra a busca e o filtro de ônibus por período e linhas.

    Esta é a principal função a ser importada e utilizada por módulos externos.

    Args:
        data_inicial (datetime.datetime): Data/hora inicial para busca no GPS.
        data_final (datetime.datetime): Data/hora final para busca no GPS.
        linhas (Container[str]): Linhas de interesse para filtragem.

    Returns:
        Iterator[Onibus]: Um iterador contendo as instâncias de Onibus filtradas.
    """
    dados_brutos: list[dict[str, Any]] = requisita_dados_gps_onibus(data_inicial, data_final)
    return filtra_linha_de_onibus(dados_brutos, linhas=linhas)


# --- Exemplo de Uso Local ---
if __name__ == "__main__":
    agora: datetime.datetime = datetime.datetime.now()
    dois_minutos_atras: datetime.datetime = agora - datetime.timedelta(seconds=120)
    
    # Testando localmente com linhas fictícias/comuns
    linhas_interesse: set[str] = {'323', '327', '397'}
    
    print(f"Executando teste local. Buscando ônibus das linhas {linhas_interesse}...")
    
    iterador_onibus: Iterator[Onibus] = obter_onibus_por_linhas_e_periodo(
        data_inicial=dois_minutos_atras,
        data_final=agora,
        linhas=linhas_interesse
    )
    
    onibus_encontrados: int = 0
    for onibus in iterador_onibus:
        onibus_encontrados += 1
        print(
            f"Linha: {onibus.linha} | "
            f"Ordem: {onibus.ordem} | "
            f"Lat: {onibus.latitude} | "
            f"Lon: {onibus.longitude} | "
            f"Vel: {onibus.velocidade} km/h"
        )
        
    if onibus_encontrados == 0:
        print("Nenhum ônibus dessas linhas foi encontrado no período selecionado.")