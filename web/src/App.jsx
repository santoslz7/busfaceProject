import { useEffect, useRef, useState } from 'react';
import { api, setToken, getToken } from './api';
import './App.css';
import Admin from './Admin';

function Auth({ onLogin }) {
  const [modo, setModo] = useState('login');
  const [f, setF] = useState({ nome: '', cpf: '', telefone: '', email: '', senha: '', consentimento_biometria: false });
  const [erro, setErro] = useState('');
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });

  async function enviar(e) {
    e.preventDefault(); setErro('');
    try {
      if (modo === 'cadastro') await api('/auth/cadastro', { method: 'POST', body: f });
      const r = await api('/auth/login', { method: 'POST', body: { email: f.email, senha: f.senha } });
      setToken(r.access_token || r.token);
      onLogin();
    } catch (err) { setErro(err.message); }
  }
  return (
    <form className="card" onSubmit={enviar}>
      <h2>{modo === 'login' ? 'Entrar' : 'Criar conta'}</h2>
      {modo === 'cadastro' && <>
        <input placeholder="Nome" value={f.nome} onChange={set('nome')} required />
        <input placeholder="CPF" value={f.cpf} onChange={set('cpf')} required />
        <input placeholder="Telefone" value={f.telefone} onChange={set('telefone')} required />
      </>}
      <input type="email" placeholder="E-mail" value={f.email} onChange={set('email')} required />
      <input type="password" placeholder="Senha" value={f.senha} onChange={set('senha')} required />
      {modo === 'cadastro' && (
        <label className="check"><input type="checkbox" checked={f.consentimento_biometria} onChange={set('consentimento_biometria')} required />
          Autorizo o uso do meu rosto para validar o embarque (LGPD).</label>)}
      {erro && <p className="erro">{erro}</p>}
      <button>{modo === 'login' ? 'Entrar' : 'Cadastrar'}</button>
      <a onClick={() => setModo(modo === 'login' ? 'cadastro' : 'login')}>
        {modo === 'login' ? 'Não tenho conta' : 'Já tenho conta'}</a>
    </form>
  );
}

function Face({ onFeito }) {
  const video = useRef(); const [msg, setMsg] = useState('');
  useEffect(() => {
    let stream;
    navigator.mediaDevices.getUserMedia({ video: true }).then((s) => { stream = s; video.current.srcObject = s; })
      .catch(() => setMsg('Não consegui acessar a câmera.'));
    return () => stream?.getTracks().forEach((t) => t.stop());
  }, []);
  async function capturar() {
    const c = document.createElement('canvas');
    c.width = video.current.videoWidth; c.height = video.current.videoHeight;
    c.getContext('2d').drawImage(video.current, 0, 0);
    const blob = await new Promise((r) => c.toBlob(r, 'image/jpeg', 0.9));
    const form = new FormData(); form.append('foto', blob, 'rosto.jpg');
    try { await api('/biometria/cadastro', { method: 'POST', form }); onFeito(); }
    catch (e) {
      const m = { nenhum_rosto: 'Nenhum rosto detectado.', varios_rostos: 'Apareceu mais de um rosto.',
        baixa_qualidade: 'Imagem ruim. Procure mais luz.' };
      setMsg(m[e.message] || e.message);
    }
  }
  return (
    <div className="card">
      <h2>Cadastre seu rosto</h2>
      <video ref={video} autoPlay playsInline muted />
      {msg && <p className="erro">{msg}</p>}
      <button onClick={capturar}>Capturar</button>
    </div>
  );
}

function Viagens({ onEscolher }) {
  const [q, setQ] = useState({ origem: '', destino: '', data: '' });
  const [lista, setLista] = useState([]);
  const [msg, setMsg] = useState('Preencha origem, destino e data e clique em Buscar.');
  const buscar = async (e) => {
    e.preventDefault(); setMsg('');
    try {
      const r = await api(`/viagens?${new URLSearchParams(q)}`);
      setLista(r); if (!r.length) setMsg('Nenhuma viagem encontrada.');
    } catch (err) { setMsg(err.message); }
  };
  return (
    <div>
      <form className="busca" onSubmit={buscar}>
        <input required placeholder="Origem" value={q.origem} onChange={(e) => setQ({ ...q, origem: e.target.value })} />
        <input required placeholder="Destino" value={q.destino} onChange={(e) => setQ({ ...q, destino: e.target.value })} />
        <input required type="date" value={q.data} onChange={(e) => setQ({ ...q, data: e.target.value })} />
        <button>Buscar</button>
      </form>
      {lista.map((v) => (
        <div className="card item" key={v.id}>
          <div><b>{v.origem} → {v.destino}</b><br />{new Date(v.partida).toLocaleString('pt-BR')}</div>
          <button onClick={() => onEscolher(v)}>Escolher poltrona</button>
        </div>))}
      {!lista.length && <p>{msg}</p>}
    </div>
  );
}

function irParaPagamento(passagemId, url) {
  localStorage.setItem('passagem_id', String(passagemId));
  window.location.href = url;
}

function Assentos({ viagem, onComprou, onVoltar }) {
  const [assentos, setAssentos] = useState([]); const [sel, setSel] = useState(null);
  const [erro, setErro] = useState(''); const [comprando, setComprando] = useState(false);
  const num = (a) => a.numero ?? a.assento ?? a.n;
  const ocupado = (a) => a.ocupado || a.status === 'ocupado';
  useEffect(() => { api(`/viagens/${viagem.id}/assentos`).then(setAssentos); }, [viagem.id]);
  async function comprar() {
    setErro(''); setComprando(true);
    try {
      const r = await api('/passagens', { method: 'POST', body: { viagem_id: viagem.id, assento: sel } });
      if (r.pagamento_url) return irParaPagamento(r.passagem_id, r.pagamento_url);
      onComprou();
    } catch (e) { setErro(e.message); setComprando(false); }
  }
  return (
    <div className="card">
      <a onClick={onVoltar}>← Voltar</a>
      <h2>{viagem.origem} → {viagem.destino}</h2>
      <div className="grid">
        {assentos.map((a) => (
          <button key={num(a)} disabled={ocupado(a)}
            className={`seat ${ocupado(a) ? 'busy' : ''} ${sel === num(a) ? 'sel' : ''}`}
            onClick={() => setSel(num(a))}>{num(a)}</button>))}
      </div>
      {erro && <p className="erro">{erro}</p>}
      <button disabled={sel == null || comprando} onClick={comprar}>
        {comprando ? 'Redirecionando...' : `Comprar poltrona ${sel ?? ''}`}
      </button>
    </div>
  );
}

function RetornoPagamento({ onConcluir }) {
  const [passagemId] = useState(() => localStorage.getItem('passagem_id'));
  const [estado, setEstado] = useState(passagemId ? 'verificando' : 'sem_id');
  const [erro, setErro] = useState('');
  const [tentativas, setTentativas] = useState(0);

  useEffect(() => {
    if (!passagemId || (estado !== 'verificando' && (estado !== 'pendente' || tentativas >= 24))) return;
    let ativo = true;
    const t = setTimeout(async () => {
      try {
        const r = await api(`/passagens/${passagemId}/verificar-pagamento`, { method: 'POST' });
        if (!ativo) return;
        if (r.status === 'valida' || r.status === 'utilizada') {
          localStorage.removeItem('passagem_id');
          setEstado('valida');
        } else {
          setTentativas((n) => n + 1);
          setEstado('pendente');
        }
      } catch (e) {
        if (ativo) { setErro(e.message); setEstado('erro'); }
      }
    }, estado === 'pendente' ? 5000 : 0);
    return () => { ativo = false; clearTimeout(t); };
  }, [passagemId, estado, tentativas]);

  function tentarNovamente() {
    setErro('');
    setTentativas(0);
    setEstado('verificando');
  }

  return (
    <div className="card">
      <h2>Retorno do pagamento</h2>
      {estado === 'sem_id' && <p>Nenhuma passagem em andamento encontrada.</p>}
      {estado === 'verificando' && <p>Confirmando pagamento com o Mercado Pago...</p>}
      {estado === 'valida' && <p>Pagamento confirmado! Sua passagem está válida.</p>}
      {estado === 'pendente' && <p>Pagamento ainda pendente. Aguardando confirmação...</p>}
      {erro && <p className="erro">{erro}</p>}
      <div style={{ display: 'flex', gap: 8 }}>
        {(estado === 'pendente' || estado === 'erro') && (
          <button onClick={tentarNovamente}>Verificar novamente</button>
        )}
        <button onClick={onConcluir}>Ir para Minhas passagens</button>
      </div>
    </div>
  );
}

function Minhas() {
  const [l, setL] = useState([]); const [erro, setErro] = useState('');
  const carregar = () => api('/passagens/minhas').then(setL).catch((e) => setErro(e.message));
  useEffect(() => { carregar(); }, []);
  async function verificar(id) {
    setErro('');
    try { await api(`/passagens/${id}/verificar-pagamento`, { method: 'POST' }); carregar(); }
    catch (e) { setErro(e.message); }
  }
  return (<>
    {erro && <p className="erro">{erro}</p>}
    {l.length ? l.map((p) => (
      <div className="card item" key={p.id}>
        <div><b>{p.origem} → {p.destino}</b><br />Poltrona {p.assento} · {p.status}</div>
        {p.status === 'pendente' && p.pagamento_url && (
          <div style={{ display: 'flex', gap: 8 }}>
            <button onClick={() => irParaPagamento(p.id, p.pagamento_url)}>Pagar agora</button>
            <button className="seat" onClick={() => verificar(p.id)}>Verificar</button>
          </div>
        )}
      </div>)) : <p>Você ainda não comprou passagens.</p>}
  </>);
}

export default function App() {
  const [logado, setLogado] = useState(!!getToken());
  const [tela, setTela] = useState('viagens');
  const [retorno, setRetorno] = useState(() => window.location.pathname === '/pagamento/retorno');
  const [viagem, setViagem] = useState(null);
  const [temFace, setTemFace] = useState(true);
  const [admin, setAdmin] = useState(false);

  async function entrou() { setLogado(true); await checarFace(); }
  async function checarFace() {
    try { const s = await api('/biometria/status'); setTemFace(!!(s.cadastrada ?? s.biometria ?? s.ok)); }
    catch { setTemFace(false); }
  }
  useEffect(() => { if (logado) { checarFace(); api('/admin/onibus').then(() => setAdmin(true)).catch(() => setAdmin(false)); } }, [logado]);
  const sair = () => { setToken(null); setLogado(false); };
  const irTela = (t) => {
    if (retorno) { window.history.replaceState(null, '', '/'); setRetorno(false); }
    setViagem(null);
    setTela(t);
  };

  if (!logado) return <main><h1>BusFace</h1><Auth onLogin={entrou} /></main>;
  if (!temFace) return <main><h1>BusFace</h1><Face onFeito={() => setTemFace(true)} /></main>;
  return (
    <main>
      <header><h1>BusFace</h1>
        <nav><a onClick={() => irTela('viagens')}>Viagens</a>
          <a onClick={() => irTela('minhas')}>Minhas passagens</a>{admin && <a onClick={() => irTela('admin')}>Admin</a>}<a onClick={sair}>Sair</a></nav></header>
      {retorno ? <RetornoPagamento onConcluir={() => irTela('minhas')} /> : <>
        {tela === 'viagens' && !viagem && <Viagens onEscolher={setViagem} />}
        {tela === 'viagens' && viagem &&
          <Assentos viagem={viagem} onVoltar={() => setViagem(null)} onComprou={() => irTela('minhas')} />}
        {tela === 'minhas' && <Minhas />}
        {tela === 'admin' && <Admin />}
      </>}
    </main>
  );
}
