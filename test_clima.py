import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect
from clima_app import app, classificar_alerta, leituras_db

client = TestClient(app)

@pytest.fixture(autouse=True)
def resetar_banco():
    leituras_db.clear()
    leituras_db.extend([
        {"cidade": "Florianópolis", "temp": 24.0, "umidade": 78},
        {"cidade": "Chapecó", "temp": 30.0, "umidade": 55},
    ])

# 1. TESTES UNITÁRIOS (Análise de Valor Limite)
@pytest.mark.parametrize("temp,umidade,esperado", [
    (29.9, 60, "NORMAL"),
    (30.0, 60, "ALERTA AMARELO"),
    (35.0, 31, "ALERTA AMARELO"),
    (35.0, 30, "ALERTA VERMELHO"),
])
def test_unitario_limites_alerta_climatico(temp, umidade, esperado):
    assert classificar_alerta(temp, umidade) == esperado

# 2. TESTE DE API (Validação de Sensor Defeituoso)
def test_api_bloqueia_temperatura_absurda():
    res = client.post("/api/leituras", json={"cidade": "Lages", "temp": 145.0, "umidade": 50})
    assert res.status_code == 422
    assert "limites físicos" in res.json()["detail"]

# 3. TESTE E2E NO DASHBOARD (KPIs, Alerta Visual e Gráfico)
def test_e2e_atualizacao_dashboard_e_grafico(page: Page):
    page.goto("http://localhost:8000")

    # Estado inicial: (24.0 + 30.0) / 2 = 27.0
    expect(page.get_by_test_id("kpi-media")).to_have_text("27.0")

    # Cadastra uma 3ª cidade (Joinville com 36.0°C e 25% umidade)
    page.get_by_label("Cidade").fill("Joinville")
    page.get_by_label("Temperatura").fill("36.0")
    page.get_by_label("Umidade").fill("25")
    page.get_by_role("button", name="Registrar Leitura").click()

    # Valida alerta e lista na tela
    expect(page.get_by_role("alert")).to_have_text("Registrado: ALERTA VERMELHO")
    expect(page.get_by_text("Joinville: 36°C (25%) - ALERTA VERMELHO")).to_be_visible()

    # Valida se o gráfico <canvas> foi desenhado
    canvas = page.locator("#graficoClima")
    expect(canvas).to_be_visible()
    box = canvas.bounding_box()
    assert box is not None and box["width"] > 200 and box["height"] > 50

    # Valida Temperatura Média esperada: (24.0 + 30.0 + 36.0) / 3 = 30.0
    expect(page.get_by_test_id("kpi-media")).to_have_text("30.0")

# 4. TESTES EXTRAS — VALORES LIMITE DE TEMPERATURA

def test_aceita_temperatura_minima():
    assert classificar_alerta(-90.0, 50) == "NORMAL"


def test_aceita_temperatura_maxima():
    assert classificar_alerta(60.0, 50) == "ALERTA AMARELO"    