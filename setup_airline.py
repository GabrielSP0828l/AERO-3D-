import os
import subprocess

PROJECT_NAME = "sistema_passagens_rust"

CARGO_TOML = """[package]
name = "sistema_passagens_rust"
version = "0.1.0"
edition = "2021"

[dependencies]
redb = "2.1"
serde = { version = "1.0", features = ["derive"] }
serde_json = "1.0"
rand = "0.8"
tiny_http = "0.12"
"""

MODELS_RS = """use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Voo {
    pub id: u32,
    pub codigo: String,
    pub origem: String,
    pub destino: String,
    pub lat_origem: f64,
    pub lon_origem: f64,
    pub lat_destino: f64,
    pub lon_destino: f64,
    pub data_partida: String,
    pub preco: f64,
    pub assentos_disponiveis: i32,
    pub ativo: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Reserva {
    pub codigo_localizador: String,
    pub nome_passageiro: String,
    pub documento: String,
    pub voo_id: u32,
}

#[derive(Debug, Deserialize)]
pub struct NovaReservaPayload {
    pub voo_id: u32,
    pub nome_passageiro: String,
    pub documento: String,
}
"""

DB_RS = """use crate::models::{Reserva, Voo};
use redb::{Database, ReadableTable, ReadableTableMetadata, TableDefinition};

const TABELA_VOOS: TableDefinition<u32, &str> = TableDefinition::new("voos");
const TABELA_RESERVAS: TableDefinition<&str, &str> = TableDefinition::new("reservas");

pub fn inicializar_banco() -> Result<Database, Box<dyn std::error::Error>> {
    let db = Database::create("passagens.redb")?;

    let write_txn = db.begin_write()?;
    let precisa_seed = {
        let table = write_txn.open_table(TABELA_VOOS)?;
        table.is_empty()?
    };

    if precisa_seed {
        let mut table = write_txn.open_table(TABELA_VOOS)?;
        let voos_iniciais = vec![
            Voo {
                id: 1,
                codigo: "AZ1020".into(),
                origem: "São Paulo (GRU)".into(),
                destino: "Salvador (SSA)".into(),
                lat_origem: -23.4356,
                lon_origem: -46.4731,
                lat_destino: -12.9086,
                lon_destino: -38.3225,
                data_partida: "2026-12-15 08:30".into(),
                preco: 650.00,
                assentos_disponiveis: 45,
                ativo: true,
            },
            Voo {
                id: 2,
                codigo: "GL2040".into(),
                origem: "Rio de Janeiro (GIG)".into(),
                destino: "Lisboa (LIS)".into(),
                lat_origem: -22.8099,
                lon_origem: -43.2505,
                lat_destino: 38.7742,
                lon_destino: -9.1342,
                data_partida: "2026-12-18 22:15".into(),
                preco: 3480.50,
                assentos_disponiveis: 2,
                ativo: true,
            },
            Voo {
                id: 3,
                codigo: "LA3090".into(),
                origem: "São Paulo (GRU)".into(),
                destino: "Nova York (JFK)".into(),
                lat_origem: -23.4356,
                lon_origem: -46.4731,
                lat_destino: 40.6413,
                lon_destino: -73.7781,
                data_partida: "2026-12-20 23:40".into(),
                preco: 4120.00,
                assentos_disponiveis: 8,
                ativo: true,
            },
            Voo {
                id: 4,
                codigo: "TP5012".into(),
                origem: "Salvador (SSA)".into(),
                destino: "Tóquio (HND)".into(),
                lat_origem: -12.9086,
                lon_origem: -38.3225,
                lat_destino: 35.5494,
                lon_destino: 139.7798,
                data_partida: "2026-12-28 11:00".into(),
                preco: 6890.00,
                assentos_disponiveis: 14,
                ativo: true,
            },
            Voo {
                id: 5,
                codigo: "AZ9999".into(),
                origem: "Brasília (BSB)".into(),
                destino: "Manaus (MAO)".into(),
                lat_origem: -15.8697,
                lon_origem: -47.9172,
                lat_destino: -3.0386,
                lon_destino: -60.0497,
                data_partida: "2025-01-10 10:00".into(),
                preco: 890.00,
                assentos_disponiveis: 10,
                ativo: false, // Voo legado inativo (cenário de manutenção)
            },
        ];

        for v in voos_iniciais {
            let json = serde_json::to_string(&v)?;
            table.insert(v.id, json.as_str())?;
        }
    }
    write_txn.commit()?;

    let write_res = db.begin_write()?;
    {
        let _ = write_res.open_table(TABELA_RESERVAS)?;
    }
    write_res.commit()?;

    Ok(db)
}

pub fn buscar_todos_voos(db: &Database) -> Result<Vec<Voo>, Box<dyn std::error::Error>> {
    let read_txn = db.begin_read()?;
    let table = read_txn.open_table(TABELA_VOOS)?;
    let mut lista = Vec::new();
    for item in table.iter()? {
        let (_, val) = item?;
        lista.push(serde_json::from_str(val.value())?);
    }
    lista.sort_by_key(|v| v.id);
    Ok(lista)
}

pub fn obter_voo(db: &Database, id: u32) -> Result<Option<Voo>, Box<dyn std::error::Error>> {
    let read_txn = db.begin_read()?;
    let table = read_txn.open_table(TABELA_VOOS)?;
    if let Some(val) = table.get(id)? {
        Ok(Some(serde_json::from_str(val.value())?))
    } else {
        Ok(None)
    }
}

pub fn salvar_voo(db: &Database, voo: &Voo) -> Result<(), Box<dyn std::error::Error>> {
    let write_txn = db.begin_write()?;
    {
        let mut table = write_txn.open_table(TABELA_VOOS)?;
        let json = serde_json::to_string(voo)?;
        table.insert(voo.id, json.as_str())?;
    }
    write_txn.commit()?;
    Ok(())
}

pub fn salvar_reserva(db: &Database, reserva: &Reserva) -> Result<(), Box<dyn std::error::Error>> {
    let write_txn = db.begin_write()?;
    {
        let mut table = write_txn.open_table(TABELA_RESERVAS)?;
        let json = serde_json::to_string(reserva)?;
        table.insert(reserva.codigo_localizador.as_str(), json.as_str())?;
    }
    write_txn.commit()?;
    Ok(())
}

pub fn buscar_todas_reservas(db: &Database) -> Result<Vec<Reserva>, Box<dyn std::error::Error>> {
    let read_txn = db.begin_read()?;
    let table = read_txn.open_table(TABELA_RESERVAS)?;
    let mut lista = Vec::new();
    for item in table.iter()? {
        let (_, val) = item?;
        lista.push(serde_json::from_str(val.value())?);
    }
    Ok(lista)
}

pub fn remover_reserva(db: &Database, localizador: &str) -> Result<Option<Reserva>, Box<dyn std::error::Error>> {
    let write_txn = db.begin_write()?;
    let removida = {
        let mut table = write_txn.open_table(TABELA_RESERVAS)?;
        let res = match table.remove(localizador)? {
            Some(val) => Some(serde_json::from_str::<Reserva>(val.value())?),
            None => None,
        };
        res
    };
    write_txn.commit()?;
    Ok(removida)
}
"""

MAIN_RS = """mod db;
mod models;

use models::{NovaReservaPayload, Reserva};
use rand::Rng;
use std::fs;
use tiny_http::{Header, Method, Response, Server, StatusCode};

fn gerar_localizador() -> String {
    const CHARSET: &[u8] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
    let mut rng = rand::thread_rng();
    (0..6)
        .map(|_| CHARSET[rng.gen_range(0..CHARSET.len())] as char)
        .collect()
}

fn json_header() -> Header {
    Header::from_bytes(&b"Content-Type"[..], &b"application/json; charset=utf-8"[..]).unwrap()
}

fn responder_json(req: tiny_http::Request, status: u16, body: String) {
    let response = Response::from_string(body)
        .with_status_code(StatusCode(status))
        .with_header(json_header());
    let _ = req.respond(response);
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let db = db::inicializar_banco()?;
    let server = Server::http("0.0.0.0:8080").expect("Falha ao iniciar servidor na porta 8080");

    println!("=========================================================");
    println!("  AERO-3D RUST ENGINE | Servidor Web & API REST Ativos   ");
    println!("  Acesse no navegador: http://localhost:8080             ");
    println!("  Banco local vinculado: passagens.redb                  ");
    println!("=========================================================");

    for mut request in server.incoming_requests() {
        let url = request.url().to_string();
        let method = request.method().clone();

        match (method, url.as_str()) {
            // Servir arquivos estáticos da interface Web 3D
            (Method::Get, "/") | (Method::Get, "/index.html") => {
                let html = fs::read_to_string("static/index.html").unwrap_or_else(|_| "<h1>Erro: static/index.html nao encontrado</h1>".into());
                let header = Header::from_bytes(&b"Content-Type"[..], &b"text/html; charset=utf-8"[..]).unwrap();
                let _ = request.respond(Response::from_string(html).with_header(header));
            }
            (Method::Get, "/style.css") => {
                let css = fs::read_to_string("static/style.css").unwrap_or_default();
                let header = Header::from_bytes(&b"Content-Type"[..], &b"text/css; charset=utf-8"[..]).unwrap();
                let _ = request.respond(Response::from_string(css).with_header(header));
            }
            (Method::Get, "/app.js") => {
                let js = fs::read_to_string("static/app.js").unwrap_or_default();
                let header = Header::from_bytes(&b"Content-Type"[..], &b"application/javascript; charset=utf-8"[..]).unwrap();
                let _ = request.respond(Response::from_string(js).with_header(header));
            }

            // API REST: Listar voos
            (Method::Get, "/api/voos") => {
                match db::buscar_todos_voos(&db) {
                    // BUG 1 (Manutenção): Retorna inclusive voos inativos (ativo == false) para o frontend
                    Ok(voos) => responder_json(request, 200, serde_json::to_string(&voos).unwrap()),
                    Err(e) => responder_json(request, 500, format!(r#"{{"erro":"{}"}}"#, e)),
                }
            }

            // API REST: Comprar passagem
            (Method::Post, "/api/reservas") => {
                let mut content = String::new();
                if request.as_reader().read_to_string(&mut content).is_err() {
                    responder_json(request, 400, r#"{"erro":"Corpo inválido"}"#.into());
                    continue;
                }

                let payload: NovaReservaPayload = match serde_json::from_str(&content) {
                    Ok(p) => p,
                    Err(_) => {
                        responder_json(request, 400, r#"{"erro":"JSON malformado"}"#.into());
                        continue;
                    }
                };

                // BUG 2 (Manutenção): Não valida se nome_passageiro ou documento estão vazios/curtos
                let mut voo = match db::obter_voo(&db, payload.voo_id) {
                    Ok(Some(v)) => v,
                    _ => {
                        responder_json(request, 404, r#"{"erro":"Voo não encontrado"}"#.into());
                        continue;
                    }
                };

                // BUG 3 (Manutenção): Permite vender quando assentos_disponiveis == 0 (< 0 em vez de <= 0)
                if voo.assentos_disponiveis < 0 {
                    responder_json(request, 409, r#"{"erro":"Voo lotado"}"#.into());
                    continue;
                }

                let localizador = gerar_localizador();
                let reserva = Reserva {
                    codigo_localizador: localizador.clone(),
                    nome_passageiro: payload.nome_passageiro,
                    documento: payload.documento,
                    voo_id: voo.id,
                };

                voo.assentos_disponiveis -= 1;
                let _ = db::salvar_voo(&db, &voo);
                let _ = db::salvar_reserva(&db, &reserva);

                responder_json(request, 201, serde_json::to_string(&reserva).unwrap());
            }

            // API REST: Listar reservas
            (Method::Get, "/api/reservas") => {
                match db::buscar_todas_reservas(&db) {
                    Ok(res) => responder_json(request, 200, serde_json::to_string(&res).unwrap()),
                    Err(e) => responder_json(request, 500, format!(r#"{{"erro":"{}"}}"#, e)),
                }
            }

            // API REST: Cancelar reserva (/api/reservas/XXXXXX)
            (Method::Delete, path) if path.starts_with("/api/reservas/") => {
                let loc = path.trim_start_matches("/api/reservas/").to_uppercase();
                match db::remover_reserva(&db, &loc) {
                    Ok(Some(reserva)) => {
                        if let Ok(Some(mut voo)) = db::obter_voo(&db, reserva.voo_id) {
                            voo.assentos_disponiveis += 1;
                            let _ = db::salvar_voo(&db, &voo);
                        }
                        responder_json(request, 200, r#"{"mensagem":"Reserva cancelada"}"#.into());
                    }
                    Ok(None) => responder_json(request, 404, r#"{"erro":"Localizador não encontrado"}"#.into()),
                    Err(e) => responder_json(request, 500, format!(r#"{{"erro":"{}"}}"#, e)),
                }
            }

            _ => responder_json(request, 404, r#"{"erro":"Rota não encontrada"}"#.into()),
        }
    }

    Ok(())
}
"""

INDEX_HTML = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AERO-3D | Sistema de Passagens Aéreas</title>
  <link rel="stylesheet" href="/style.css" />
  <!-- Three.js & OrbitControls via CDN -->
  <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>
</head>
<body>
  <!-- Canvas 3D em tela cheia -->
  <div id="canvas-container"></div>

  <!-- HUD Superior -->
  <header class="hud-header">
    <div class="brand">
      <span class="pulse-dot"></span>
      <h1>AERO<span>3D</span></h1>
      <small>RUST + REDB TELEMETRY BOOKING</small>
    </div>
    <div class="hud-stats">
      <div class="stat-box">
        <span class="stat-label">ROTAS ATIVAS</span>
        <span id="stat-voos" class="stat-val">--</span>
      </div>
      <div class="stat-box">
        <span class="stat-label">RESERVAS EMITIDAS</span>
        <span id="stat-reservas" class="stat-val">--</span>
      </div>
    </div>
  </header>

  <!-- Painel Esquerdo: Lista de Voos e Compra -->
  <aside class="glass-panel left-panel">
    <h2>Malha Aérea Disponível</h2>
    <p class="subtitle">Selecione um voo para focar a rota no globo 3D</p>
    <div id="lista-voos" class="flight-list"></div>
  </aside>

  <!-- Painel Direito: Emissão de Bilhete & Localizador -->
  <aside class="glass-panel right-panel">
    <div id="painel-compra">
      <h2>Emitir Bilhete</h2>
      <div id="voo-selecionado-info" class="selected-flight-card">
        Nenhum voo selecionado
      </div>
      <form id="form-compra">
        <label>Nome Completo do Passageiro</label>
        <input type="text" id="input-nome" placeholder="Ex: Marina Silva" />

        <label>CPF ou Passaporte</label>
        <input type="text" id="input-doc" placeholder="Ex: 123.456.789-00" />

        <button type="submit" class="btn-primary">Confirmar Reserva</button>
      </form>
      <div id="feedback-msg" class="feedback"></div>
    </div>

    <hr class="divider" />

    <div id="painel-reservas">
      <h2>Bilhetes Emitidos (<span id="count-res">0</span>)</h2>
      <div id="lista-reservas" class="bookings-list"></div>
    </div>
  </aside>

  <script src="/app.js"></script>
</body>
</html>
"""

STYLE_CSS = """* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
  font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
}

body {
  background: #030712;
  color: #f8fafc;
  overflow: hidden;
  height: 100vh;
  width: 100vw;
}

#canvas-container {
  position: fixed;
  inset: 0;
  z-index: 1;
}

.hud-header {
  position: fixed;
  top: 20px;
  left: 24px;
  right: 24px;
  z-index: 10;
  display: flex;
  justify-content: space-between;
  align-items: center;
  pointer-events: none;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  background: rgba(15, 23, 42, 0.72);
  backdrop-filter: blur(14px);
  padding: 10px 20px;
  border-radius: 999px;
  border: 1px solid rgba(56, 189, 248, 0.3);
}

.pulse-dot {
  width: 10px;
  height: 10px;
  background: #38bdf8;
  border-radius: 50%;
  box-shadow: 0 0 12px #38bdf8;
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(1.3); }
}

.brand h1 {
  font-size: 1.2rem;
  letter-spacing: 2px;
  font-weight: 800;
}

.brand h1 span {
  color: #38bdf8;
}

.brand small {
  font-size: 0.7rem;
  color: #94a3b8;
  letter-spacing: 1px;
  border-left: 1px solid #334155;
  padding-left: 12px;
}

.hud-stats {
  display: flex;
  gap: 12px;
}

.stat-box {
  background: rgba(15, 23, 42, 0.72);
  backdrop-filter: blur(14px);
  border: 1px solid rgba(148, 163, 184, 0.2);
  padding: 8px 18px;
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}

.stat-label {
  font-size: 0.65rem;
  color: #94a3b8;
  letter-spacing: 1px;
}

.stat-val {
  font-size: 1.15rem;
  font-weight: 700;
  color: #38bdf8;
}

.glass-panel {
  position: fixed;
  top: 90px;
  bottom: 24px;
  width: 360px;
  z-index: 10;
  background: rgba(15, 23, 42, 0.72);
  backdrop-filter: blur(18px);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 20px;
  padding: 22px;
  display: flex;
  flex-direction: column;
  box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.7);
}

.left-panel { left: 24px; }
.right-panel { right: 24px; }

h2 {
  font-size: 1rem;
  text-transform: uppercase;
  letter-spacing: 1.2px;
  color: #e2e8f0;
  margin-bottom: 4px;
}

.subtitle {
  font-size: 0.78rem;
  color: #94a3b8;
  margin-bottom: 16px;
}

.flight-list, .bookings-list {
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-right: 4px;
}

.flight-card {
  background: rgba(30, 41, 59, 0.65);
  border: 1px solid rgba(148, 163, 184, 0.15);
  border-radius: 12px;
  padding: 14px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.flight-card:hover {
  border-color: #38bdf8;
  transform: translateY(-2px);
}

.flight-card.active {
  background: rgba(14, 116, 144, 0.35);
  border-color: #38bdf8;
  box-shadow: 0 0 20px rgba(56, 189, 248, 0.2);
}

.flight-top {
  display: flex;
  justify-content: space-between;
  font-weight: 700;
  font-size: 0.9rem;
  color: #38bdf8;
  margin-bottom: 6px;
}

.flight-route {
  font-size: 0.95rem;
  font-weight: 600;
  margin-bottom: 6px;
}

.flight-meta {
  display: flex;
  justify-content: space-between;
  font-size: 0.75rem;
  color: #cbd5e1;
}

.badge-inactive {
  background: #ef4444;
  color: white;
  font-size: 0.65rem;
  padding: 2px 6px;
  border-radius: 4px;
}

.selected-flight-card {
  background: rgba(2, 132, 199, 0.15);
  border: 1px dashed rgba(56, 189, 248, 0.4);
  padding: 12px;
  border-radius: 10px;
  font-size: 0.85rem;
  margin: 10px 0 14px;
  color: #bae6fd;
}

form {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

label {
  font-size: 0.75rem;
  color: #94a3b8;
}

input {
  background: rgba(15, 23, 42, 0.85);
  border: 1px solid #334155;
  color: #f8fafc;
  padding: 10px 12px;
  border-radius: 8px;
  font-size: 0.88rem;
  outline: none;
}

input:focus {
  border-color: #38bdf8;
}

.btn-primary {
  margin-top: 6px;
  background: linear-gradient(135deg, #0284c7, #38bdf8);
  color: #0f172a;
  font-weight: 700;
  border: none;
  padding: 11px;
  border-radius: 8px;
  cursor: pointer;
  transition: opacity 0.2s;
}

.btn-primary:hover {
  opacity: 0.9;
}

.feedback {
  margin-top: 8px;
  font-size: 0.8rem;
  min-height: 18px;
}

.divider {
  border: none;
  border-top: 1px solid rgba(148, 163, 184, 0.15);
  margin: 16px 0;
}

.booking-item {
  background: rgba(30, 41, 59, 0.6);
  border: 1px solid rgba(148, 163, 184, 0.15);
  border-radius: 10px;
  padding: 10px 12px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 0.8rem;
}

.loc-code {
  font-family: monospace;
  font-weight: 700;
  color: #38bdf8;
  font-size: 0.9rem;
}

.btn-cancel {
  background: rgba(239, 68, 68, 0.2);
  color: #fca5a5;
  border: 1px solid rgba(239, 68, 68, 0.4);
  padding: 5px 9px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.72rem;
}

.btn-cancel:hover {
  background: #ef4444;
  color: white;
}
"""

APP_JS = """let scene, camera, renderer, controls, globeGroup;
let voosCache = [];
let vooSelecionado = null;
let rotasMeshes = [];
let avioesAnimados = [];

const GLOBE_RADIUS = 5;

function initThree() {
  const container = document.getElementById('canvas-container');
  scene = new THREE.Scene();

  camera = new THREE.PerspectiveCamera(45, window.innerWidth / window.innerHeight, 0.1, 1000);
  camera.position.set(0, 3, 15);

  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.setPixelRatio(window.devicePixelRatio);
  container.appendChild(renderer.domElement);

  controls = new THREE.OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.05;
  controls.minDistance = 7.5;
  controls.maxDistance = 25;

  // Iluminação espacial
  const ambientLight = new THREE.AmbientLight(0x334155, 1.5);
  scene.add(ambientLight);

  const dirLight = new THREE.DirectionalLight(0x38bdf8, 2);
  dirLight.position.set(10, 10, 10);
  scene.add(dirLight);

  globeGroup = new THREE.Group();
  scene.add(globeGroup);

  // Esfera Principal (Globo)
  const sphereGeo = new THREE.SphereGeometry(GLOBE_RADIUS, 64, 64);
  const sphereMat = new THREE.MeshPhongMaterial({
    color: 0x091326,
    emissive: 0x040b18,
    specular: 0x1e3a8a,
    shininess: 25,
  });
  const earth = new THREE.Mesh(sphereGeo, sphereMat);
  globeGroup.add(earth);

  // Malha Geodésica Wireframe
  const wireGeo = new THREE.SphereGeometry(GLOBE_RADIUS + 0.03, 32, 32);
  const wireMat = new THREE.MeshBasicMaterial({
    color: 0x1d4ed8,
    wireframe: true,
    transparent: true,
    opacity: 0.16,
  });
  globeGroup.add(new THREE.Mesh(wireGeo, wireMat));

  // Atmosfera Glow
  const atmoGeo = new THREE.SphereGeometry(GLOBE_RADIUS + 0.35, 64, 64);
  const atmoMat = new THREE.MeshBasicMaterial({
    color: 0x38bdf8,
    transparent: true,
    opacity: 0.07,
    side: THREE.BackSide,
  });
  globeGroup.add(new THREE.Mesh(atmoGeo, atmoMat));

  // Campo de Estrelas
  const starsGeo = new THREE.BufferGeometry();
  const starCount = 1500;
  const posArray = new Float32Array(starCount * 3);
  for (let i = 0; i < starCount * 3; i++) {
    posArray[i] = (Math.random() - 0.5) * 120;
  }
  starsGeo.setAttribute('position', new THREE.BufferAttribute(posArray, 3));
  const starsMat = new THREE.PointsMaterial({ size: 0.12, color: 0x94a3b8 });
  scene.add(new THREE.Points(starsGeo, starsMat));

  window.addEventListener('resize', () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
  });

  animate();
}

function latLonToVector3(lat, lon, radius) {
  const phi = (90 - lat) * (Math.PI / 180);
  const theta = (lon + 180) * (Math.PI / 180);
  const x = -(radius * Math.sin(phi) * Math.cos(theta));
  const z = radius * Math.sin(phi) * Math.sin(theta);
  const y = radius * Math.cos(phi);
  return new THREE.Vector3(x, y, z);
}

function desenharRotas3D(voos) {
  rotasMeshes.forEach(m => globeGroup.remove(m));
  rotasMeshes = [];
  avioesAnimados = [];

  voos.forEach(voo => {
    const start = latLonToVector3(voo.lat_origem, voo.lon_origem, GLOBE_RADIUS);
    const end = latLonToVector3(voo.lat_destino, voo.lon_destino, GLOBE_RADIUS);

    const isSelected = vooSelecionado && vooSelecionado.id === voo.id;
    const cor = !voo.ativo ? 0xef4444 : isSelected ? 0xfacc15 : 0x38bdf8;

    // Marcadores de Aeroporto
    [start, end].forEach(pt => {
      const dot = new THREE.Mesh(
        new THREE.SphereGeometry(isSelected ? 0.13 : 0.08, 16, 16),
        new THREE.MeshBasicMaterial({ color: cor })
      );
      dot.position.copy(pt);
      globeGroup.add(dot);
      rotasMeshes.push(dot);
    });

    // Arco Bézier orbital
    const mid = start.clone().add(end).multiplyScalar(0.5);
    const dist = start.distanceTo(end);
    mid.normalize().multiplyScalar(GLOBE_RADIUS + dist * 0.35);

    const curve = new THREE.QuadraticBezierCurve3(start, mid, end);
    const points = curve.getPoints(60);
    const lineGeo = new THREE.BufferGeometry().setFromPoints(points);
    const lineMat = new THREE.LineBasicMaterial({
      color: cor,
      transparent: true,
      opacity: isSelected ? 1.0 : 0.45,
    });
    const arcLine = new THREE.Line(lineGeo, lineMat);
    globeGroup.add(arcLine);
    rotasMeshes.push(arcLine);

    // Aeronave (pulso luminoso percorrendo o arco)
    const planeMesh = new THREE.Mesh(
      new THREE.SphereGeometry(isSelected ? 0.11 : 0.07, 12, 12),
      new THREE.MeshBasicMaterial({ color: 0xffffff })
    );
    globeGroup.add(planeMesh);
    rotasMeshes.push(planeMesh);
    avioesAnimados.push({ mesh: planeMesh, curve, t: Math.random(), speed: isSelected ? 0.006 : 0.003 });
  });
}

function animate() {
  requestAnimationFrame(animate);
  if (!vooSelecionado) {
    globeGroup.rotation.y += 0.0018;
  }
  avioesAnimados.forEach(item => {
    item.t = (item.t + item.speed) % 1;
    item.mesh.position.copy(item.curve.getPoint(item.t));
  });
  controls.update();
  renderer.render(scene, camera);
}

async function carregarDados() {
  const [resVoos, resReservas] = await Promise.all([
    fetch('/api/voos'),
    fetch('/api/reservas')
  ]);
  voosCache = await resVoos.json();
  const reservas = await resReservas.json();

  document.getElementById('stat-voos').textContent = voosCache.length;
  document.getElementById('stat-reservas').textContent = reservas.length;
  document.getElementById('count-res').textContent = reservas.length;

  renderizarVoos(voosCache);
  renderizarReservas(reservas);
  desenharRotas3D(voosCache);
}

function renderizarVoos(voos) {
  const container = document.getElementById('lista-voos');
  container.innerHTML = '';

  voos.forEach(v => {
    const card = document.createElement('div');
    card.className = 'flight-card' + (vooSelecionado && vooSelecionado.id === v.id ? ' active' : '');
    card.innerHTML = `
      <div class="flight-top">
        <span>VOO ${v.codigo}</span>
        <span>R$ ${v.preco.toFixed(2)}</span>
      </div>
      <div class="flight-route">${v.origem} → ${v.destino}</div>
      <div class="flight-meta">
        <span>${v.data_partida}</span>
        <span>Assentos: <strong>${v.assentos_disponiveis}</strong> ${!v.ativo ? '<span class="badge-inactive">INATIVO</span>' : ''}</span>
      </div>
    `;
    card.onclick = () => selecionarVoo(v);
    container.appendChild(card);
  });
}

function selecionarVoo(voo) {
  vooSelecionado = voo;
  document.getElementById('voo-selecionado-info').innerHTML = `
    <strong>${voo.codigo}</strong>: ${voo.origem} → ${voo.destino}<br/>
    <small>Partida: ${voo.data_partida} | Valor: R$ ${voo.preco.toFixed(2)}</small>
  `;
  renderizarVoos(voosCache);
  desenharRotas3D(voosCache);
}

function renderizarReservas(reservas) {
  const container = document.getElementById('lista-reservas');
  container.innerHTML = '';

  reservas.forEach(r => {
    const div = document.createElement('div');
    div.className = 'booking-item';
    div.innerHTML = `
      <div>
        <div class="loc-code">#${r.codigo_localizador}</div>
        <div>${r.nome_passageiro}</div>
        <small style="color:#94a3b8">Doc: ${r.documento} | Voo ID: ${r.voo_id}</small>
      </div>
      <button class="btn-cancel" onclick="cancelarReserva('${r.codigo_localizador}')">Cancelar</button>
    `;
    container.appendChild(div);
  });
}

document.getElementById('form-compra').addEventListener('submit', async (e) => {
  e.preventDefault();
  const feedback = document.getElementById('feedback-msg');

  if (!vooSelecionado) {
    feedback.style.color = '#f87171';
    feedback.textContent = 'Selecione um voo na lista à esquerda primeiro.';
    return;
  }

  const payload = {
    voo_id: vooSelecionado.id,
    nome_passageiro: document.getElementById('input-nome').value,
    documento: document.getElementById('input-doc').value,
  };

  const resp = await fetch('/api/reservas', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  const data = await resp.json();
  if (resp.ok) {
    feedback.style.color = '#4ade80';
    feedback.textContent = `Bilhete emitido! Localizador: ${data.codigo_localizador}`;
    document.getElementById('input-nome').value = '';
    document.getElementById('input-doc').value = '';
    await carregarDados();
  } else {
    feedback.style.color = '#f87171';
    feedback.textContent = data.erro || 'Erro ao emitir bilhete.';
  }
});

async function cancelarReserva(localizador) {
  await fetch(`/api/reservas/${localizador}`, { method: 'DELETE' });
  await carregarDados();
}

initThree();
carregarDados();
"""

def create_project():
    src_dir = os.path.join(PROJECT_NAME, "src")
    static_dir = os.path.join(PROJECT_NAME, "static")
    os.makedirs(src_dir, exist_ok=True)
    os.makedirs(static_dir, exist_ok=True)

    files = {
        os.path.join(PROJECT_NAME, "Cargo.toml"): CARGO_TOML,
        os.path.join(src_dir, "db.rs"): DB_RS,
        os.path.join(src_dir, "models.rs"): MODELS_RS,
        os.path.join(src_dir, "main.rs"): MAIN_RS,
        os.path.join(static_dir, "index.html"): INDEX_HTML,
        os.path.join(static_dir, "style.css"): STYLE_CSS,
        os.path.join(static_dir, "app.js"): APP_JS,
    }

    for path, content in files.items():
        with open(path, "w", encoding="utf-8") as f:
            f.write(content.strip() + "\n")
        print(f"Criado: {path}")

    print("\nVerificando compilação (Rust puro + HTTP Server + Redb)...")
    subprocess.run(["cargo", "check"], cwd=PROJECT_NAME, check=True)
    print(f"\nProjeto '{PROJECT_NAME}' criado com sucesso!")
    print(f"Para iniciar o servidor pelo terminal:\n  cd {PROJECT_NAME}\n  cargo run")

if __name__ == "__main__":
    create_project()