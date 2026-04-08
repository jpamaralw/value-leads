# Requirements: VALUE Leads Scraper

**Defined:** 2026-04-07
**Core Value:** Entregar 400+ leads qualificados de empresas brasileiras com vaga financeira aberta — com CNPJ — prontos para enriquecimento e outreach da VALUE.

## v1 Requirements

### Session (LinkedIn Auth)

- [ ] **SES-01**: Usuário pode clicar em "Login LinkedIn" na UI e um browser Chromium abre para login manual
- [ ] **SES-02**: Sessão LinkedIn persiste entre execuções via `browser_profile/` — não precisa re-logar
- [ ] **SES-03**: Sistema verifica automaticamente se ainda está logado antes de cada operação de scraping
- [ ] **SES-04**: UI exibe status claro: "Sessão ativa ✓" ou "Não logado — faça login"

### Stage 1 — Vagas (LinkedIn Jobs Scraper)

- [ ] **VAG-01**: Usuário pode buscar vagas por cargo (CFO, Controller, Assistente Financeiro, Diretor Financeiro) diretamente na UI
- [ ] **VAG-02**: Busca aplica filtros de País (Brasil) e Tipo de trabalho (Remoto / Híbrido / Presencial) selecionáveis
- [ ] **VAG-03**: Sistema navega automaticamente por múltiplas páginas de resultados até atingir o limite definido
- [ ] **VAG-04**: Para cada vaga extraída: nome da empresa, cargo, localização, URL da vaga, URL da página da empresa no LinkedIn
- [ ] **VAG-05**: Sistema detecta página vazia (sem resultados) como sinal de rate-limit e para a execução com aviso
- [ ] **VAG-06**: Limite configurável de vagas por execução (padrão: 20, máximo: 100) com aviso ao usuário se truncado

### Stage 2 — Decisores (Profile Scraper)

- [ ] **DEC-01**: Usuário pode colar lista de URLs de perfis LinkedIn (um por linha) na UI
- [ ] **DEC-02**: Para cada perfil extraído: nome, cargo, empresa, localização, URL do perfil LinkedIn
- [ ] **DEC-03**: Sistema busca automaticamente o CNPJ da empresa via API pública (cnpj.ws / BrasilAPI) pelo nome da empresa
- [ ] **DEC-04**: Campo CNPJ sempre presente no registro — preenchido automaticamente se encontrado, vazio se não encontrado
- [ ] **DEC-05**: Cada lead recebe tag de fonte: `vaga` (veio de Stage 1) ou `perfil_direto` (URL colado manualmente)
- [ ] **DEC-06**: URLs não-LinkedIn ou malformadas são ignoradas com log de erro por URL (não aborta o lote)

### Anti-ban & Segurança

- [ ] **ABN-01**: Delay jittered entre requisições: `random.uniform(3.5, 6.5)` segundos — nunca fixo
- [ ] **ABN-02**: Browser lança com `--disable-blink-features=AutomationControlled` e `navigator.webdriver` patchado via `add_init_script()`
- [ ] **ABN-03**: `browser_profile/` e `leads.db` listados em `.gitignore` antes do primeiro commit (PII protection)
- [ ] **ABN-04**: Sessão expirada detectada por URL redirect (`/authwall`) — exibe erro claro, não dados vazios silenciosos

### Storage

- [ ] **STR-01**: Todos os leads salvos em SQLite com schema: `nome, cargo, empresa, localizacao, url_perfil, url_empresa, cnpj, fonte, scraped_at`
- [ ] **STR-02**: Deduplicação por `url_perfil` via `UNIQUE` constraint + `INSERT OR IGNORE` — duplicatas mostradas na UI, não silenciosas
- [ ] **STR-03**: Banco inclui `migrate_db()` para atualizações de schema sem perda de dados

### Export

- [ ] **EXP-01**: Exportação Excel incremental — nunca apaga dados existentes, sempre acrescenta
- [ ] **EXP-02**: Planilha com cabeçalho formatado VALUE: fundo `#1B2A4A`, texto branco, colunas auto-ajustadas
- [ ] **EXP-03**: Colunas exportadas: Nome, Cargo, Empresa, Localização, URL Perfil, URL Empresa, CNPJ, Fonte, Data Captura
- [ ] **EXP-04**: Escrita atômica (arquivo temp → `shutil.move`) — crash não corrompe planilha existente
- [ ] **EXP-05**: Botão de download direto na UI via `st.download_button()`

### Interface (Streamlit)

- [ ] **UI-01**: Interface com 4 tabs: **Login** / **Vagas** / **Decisores** / **Exportar**
- [ ] **UI-02**: Tab Vagas: campo de busca por cargo, seletores de filtro, botão iniciar, progresso por URL em tempo real
- [ ] **UI-03**: Tab Decisores: área de texto para colar URLs, botão iniciar, progresso por URL em tempo real
- [ ] **UI-04**: Tabela de resultados exibida ao final de cada scraping com todos os campos capturados
- [ ] **UI-05**: Tab Exportar: botão download Excel, contador de leads no banco, data do último export

---

## v2 Requirements

### Histórico & Filtragem
- **HIS-01**: Tab Histórico com todos os leads do banco com filtros por data, fonte, cargo
- **HIS-02**: Re-exportação com filtros de data ou fonte
- **HIS-03**: Marcação de leads como "contatado" ou "descartado"

### Enriquecimento Avançado
- **ENR-01**: Integração direta com Assertiva via API para enriquecimento em lote
- **ENR-02**: Busca de e-mail corporativo pelo nome + domínio da empresa

### CRM
- **CRM-01**: Exportação para HubSpot / Pipedrive via API
- **CRM-02**: Deduplicação cross-CRM antes de exportar

### Automação
- **AUT-01**: Agendamento de scraping recorrente (ex: toda segunda-feira)
- **AUT-02**: Notificação por e-mail quando lote terminar

---

## Out of Scope

| Feature | Reason |
|---------|--------|
| Apollo, Hunter.io, qualquer API paga de dados | Usuário tem Assertiva própria; custo desnecessário |
| Login automático LinkedIn (selenium fill) | Viola ToS LinkedIn + alto risco de ban |
| Modo headless | Detectado por LinkedIn; headless=False obrigatório |
| Proxy rotation | Volume controlado (20 URLs/run) não justifica; adiciona complexidade |
| Disparo de mensagens LinkedIn / InMail | Escopo deste projeto é captura, não contato |
| Enriquecimento CNPJ via Assertiva (v1) | API gratuita resolve para v1; integração Assertiva é v2 |
| Mais de 100 URLs por execução única | Anti-ban; múltiplas sessões para volumes maiores |

---

## Traceability

*Preenchido durante criação do roadmap.*

| Requirement | Phase | Status |
|-------------|-------|--------|
| SES-01 a SES-04 | — | Pending |
| VAG-01 a VAG-06 | — | Pending |
| DEC-01 a DEC-06 | — | Pending |
| ABN-01 a ABN-04 | — | Pending |
| STR-01 a STR-03 | — | Pending |
| EXP-01 a EXP-05 | — | Pending |
| UI-01 a UI-05 | — | Pending |
