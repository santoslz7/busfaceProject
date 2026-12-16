import { useEffect, useState } from 'react';
import { api } from './api';

function Form({ titulo, campos, rota, aoCriar }) {
  const [v, setV] = useState({});
  const [msg, setMsg] = useState('');
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value });

  async function enviar(e) {
    e.preventDefault(); setMsg('');
    const body = {};
    campos.forEach((c) => {
      const x = v[c.k];
      if (x === undefined || x === '') return;
      body[c.k] = c.num ? Number(x) : x;
    });
    try { await api(rota, { method: 'POST', body }); setV({}); setMsg('Salvo!'); aoCriar(); }
    catch (err) { setMsg(err.message); }
  }

  return (
    <form className="card" onSubmit={enviar}>
      <b>{titulo}</b>
      {campos.map((c) => (
        <label key={c.k} className="campo">
          {c.label}
          {c.options ? (
            <select required value={v[c.k] ?? ''} onChange={set(c.k)}>
              <option value="">Escolha...</option>
              {c.options.map((o) => <option key={o.v} value={o.v}>{o.l}</option>)}
            </select>
          ) : (
            <input required={!c.opcional} type={c.type || 'text'} value={v[c.k] ?? ''} onChange={set(c.k)} />
          )}
        </label>
      ))}
      <button>Salvar</button>
      {msg && <p>{msg}</p>}
    </form>
  );
}

export default function Admin() {
  const [onibus, setOnibus] = useState([]);
  const [rotas, setRotas] = useState([]);
  const [viagens, setViagens] = useState([]);
  const carregar = () => {
    api('/admin/onibus').then(setOnibus);
    api('/admin/rotas').then(setRotas);
    api('/admin/viagens').then(setViagens);
  };
  useEffect(carregar, []);

  return (
    <div>
      <h2>Painel do administrador</h2>
      <Form titulo="1. Cadastrar ônibus" rota="/admin/onibus" aoCriar={carregar} campos={[
        { k: 'placa', label: 'Placa' },
        { k: 'modelo', label: 'Modelo', opcional: true },
        { k: 'capacidade', label: 'Capacidade (poltronas)', type: 'number', num: true },
      ]} />
      <Form titulo="2. Cadastrar rota" rota="/admin/rotas" aoCriar={carregar} campos={[
        { k: 'origem', label: 'Origem' },
        { k: 'destino', label: 'Destino' },
      ]} />
      <Form titulo="3. Cadastrar viagem" rota="/admin/viagens" aoCriar={carregar} campos={[
        { k: 'rota_id', label: 'Rota', num: true, options: rotas.map((r) => ({ v: r.id, l: `${r.origem} → ${r.destino}` })) },
        { k: 'onibus_id', label: 'Ônibus', num: true, options: onibus.map((o) => ({ v: o.id, l: o.placa })) },
        { k: 'partida', label: 'Saída', type: 'datetime-local' },
        { k: 'preco', label: 'Preço (R$)', type: 'number', num: true },
      ]} />
      <h3>Viagens cadastradas</h3>
      {viagens.map((v) => (
        <div className="card" key={v.id}>
          Viagem {v.id} · {v.partida && new Date(v.partida).toLocaleString('pt-BR')}
        </div>
      ))}
      {!viagens.length && <p>Nenhuma viagem ainda.</p>}
    </div>
  );
}
