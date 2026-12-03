import os

patches = {
    "01_correcao_compilacao_db.patch": (
        "diff --git a/src/db.rs b/src/db.rs\n"
        "--- a/src/db.rs\n"
        "+++ b/src/db.rs\n"
        "@@ -107,7 +107,7 @@\n"
        " pub fn buscar_todos_voos(db: &Database) -> Result<Vec<Voo>, Box<dyn std::error::Error>> {\n"
        "     let read_txn = db.begin_read()?;\n"
        "     let table = read_txn.open_table(TABELA_VOOS)?;\n"
        "-    let mut lista = Vec::new();\n"
        "+    let mut lista: Vec<Voo> = Vec::new();\n"
        "     for item in table.iter()? {\n"
        "         let (_, val) = item?;\n"
        "         lista.push(serde_json::from_str(val.value())?);\n"
    ),
    "02_correcao_rotas_inativas.patch": (
        "diff --git a/src/main.rs b/src/main.rs\n"
        "--- a/src/main.rs\n"
        "+++ b/src/main.rs\n"
        "@@ -60,8 +60,11 @@\n"
        "             // API REST: Listar voos\n"
        '             (Method::Get, "/api/voos") => {\n'
        "                 match db::buscar_todos_voos(&db) {\n"
        "-                    // BUG 1 (Manutenção): Retorna inclusive voos inativos (ativo == false) para o frontend\n"
        "-                    Ok(voos) => responder_json(request, 200, serde_json::to_string(&voos).unwrap()),\n"
        "+                    // CORREÇÃO BUG 1: expõe somente rotas ativas; o contrato JSON (array de Voo) é mantido\n"
        "+                    Ok(voos) => {\n"
        "+                        let ativos: Vec<_> = voos.into_iter().filter(|v| v.ativo).collect();\n"
        "+                        responder_json(request, 200, serde_json::to_string(&ativos).unwrap())\n"
        "+                    }\n"
        '                     Err(e) => responder_json(request, 500, format!(r#"{{"erro":"{}"}}"#, e)),\n'
        "                 }\n"
        "             }\n"
        "@@ -91,6 +94,12 @@\n"
        "                     }\n"
        "                 };\n"
        " \n"
        "+                // CORREÇÃO BUG 1 (venda direta via API): rota desativada não pode ser vendida\n"
        "+                if !voo.ativo {\n"
        '+                    responder_json(request, 404, r#"{"erro":"Voo não encontrado ou desativado"}"#.into());\n'
        "+                    continue;\n"
        "+                }\n"
        "+ \n"
        "                 // BUG 3 (Manutenção): Permite vender quando assentos_disponiveis == 0 (< 0 em vez de <= 0)\n"
        "                 if voo.assentos_disponiveis < 0 {\n"
        '                     responder_json(request, 409, r#"{"erro":"Voo lotado"}"#.into());\n'
    ),
    "03_correcao_validacao_passageiro.patch": (
        "diff --git a/src/main.rs b/src/main.rs\n"
        "--- a/src/main.rs\n"
        "+++ b/src/main.rs\n"
        "@@ -14,6 +14,35 @@\n"
        "         .collect()\n"
        " }\n"
        " \n"
        "+fn validar_passageiro(nome: &str, documento: &str) -> Result<(String, String), &'static str> {\n"
        "+    let nome = nome.trim();\n"
        "+    let documento = documento.trim();\n"
        '+    if nome.is_empty() { return Err("Nome do passageiro é obrigatório"); }\n'
        '+    if !(3..=100).contains(&nome.chars().count()) { return Err("Nome deve ter entre 3 e 100 caracteres"); }\n'
        '+    if nome.chars().any(|c| c.is_control() || c.is_ascii_digit()) { return Err("Nome contém caracteres inválidos"); }\n'
        '+    if documento.is_empty() { return Err("Documento é obrigatório"); }\n'
        "+    let norm: String = documento.chars().filter(|c| !matches!(*c, '.' | '-' | ' ')).collect();\n"
        '+    if norm.is_empty() || !norm.chars().all(|c| c.is_ascii_alphanumeric()) { return Err("Documento inválido"); }\n'
        "+    let cpf_ok = norm.chars().all(|c| c.is_ascii_digit()) && norm.len() == 11 && norm.bytes().any(|b| b != norm.as_bytes()[0]);\n"
        "+    let pass_ok = (6..=9).contains(&norm.len());\n"
        '+    if !cpf_ok && !pass_ok { return Err("Informe um CPF (11 dígitos) ou passaporte (6 a 9 caracteres)"); }\n'
        "+    Ok((nome.to_string(), documento.to_string()))\n"
        "+}\n"
        "+ \n"
        " fn json_header() -> Header {\n"
        '     Header::from_bytes(&b"Content-Type"[..], &b"application/json; charset=utf-8"[..]).unwrap()\n'
        " }\n"
        "@@ -85,7 +114,16 @@\n"
        "                     }\n"
        "                 };\n"
        " \n"
        "-                // BUG 2 (Manutenção): Não valida se nome_passageiro ou documento estão vazios/curtos\n"
        "+                // CORREÇÃO BUG 2: valida nome e documento antes de consultar o voo (HTTP 400)\n"
        "+                let (nome_passageiro, documento) =\n"
        "+                    match validar_passageiro(&payload.nome_passageiro, &payload.documento) {\n"
        "+                        Ok(dados) => dados,\n"
        "+                        Err(msg) => {\n"
        '+                            responder_json(request, 400, serde_json::json!({ "erro": msg }).to_string());\n'
        "+                            continue;\n"
        "+                        }\n"
        "+                    };\n"
        "+ \n"
        "                 let mut voo = match db::obter_voo(&db, payload.voo_id) {\n"
        "                     Ok(Some(v)) => v,\n"
        "                     _ => {\n"
        "@@ -109,8 +147,8 @@\n"
        "                 let localizador = gerar_localizador();\n"
        "                 let reserva = Reserva {\n"
        "                     codigo_localizador: localizador.clone(),\n"
        "-                    nome_passageiro: payload.nome_passageiro,\n"
        "-                    documento: payload.documento,\n"
        "+                    nome_passageiro,\n"
        "+                    documento,\n"
        "                     voo_id: voo.id,\n"
        "                 };\n"
        " \n"
    ),
    "04_correcao_overbooking.patch": (
        "diff --git a/src/main.rs b/src/main.rs\n"
        "--- a/src/main.rs\n"
        "+++ b/src/main.rs\n"
        "@@ -135,8 +135,8 @@\n"
        "                     continue;\n"
        "                 }\n"
        " \n"
        "-                // BUG 3 (Manutenção): Permite vender quando assentos_disponiveis == 0 (< 0 em vez de <= 0)\n"
        "-                if voo.assentos_disponiveis < 0 {\n"
        "+                // CORREÇÃO BUG 3: condição de fronteira (off-by-one); 0 assentos já significa voo lotado\n"
        "+                if voo.assentos_disponiveis <= 0 {\n"
        '                     responder_json(request, 409, r#"{"erro":"Voo lotado"}"#.into());\n'
        "                     continue;\n"
        "                 }\n"
    ),
}

for filename, content in patches.items():
    crlf_content = content.replace("\r\n", "\n").replace("\n", "\r\n")
    with open(filename, "wb") as f:
        f.write(crlf_content.encode("utf-8"))
    print(f"Gerado: {filename}")
