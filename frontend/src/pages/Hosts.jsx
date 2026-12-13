import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import Icon from '../components/Icon'
import {
  ConfirmDialog, Empty, EnvTag, ErrorBox, Field, Modal, Pagination, Spinner, StatusBadge, TYPE_TEXT,
  fmtAgo, fmtMs, useToast,
} from '../components/ui'
import { useApi, useDebounced } from '../hooks/useApi'
import { useAuth } from '../hooks/useAuth'
import { t } from '../i18n'

const LIMIT = 25
const COLUMNS = [
  ['name', 'Имя / IP'], ['status', 'Статус'], ['project', 'Проект'], ['environment', 'Окружение'],
  ['type', 'Тип'], ['cpu', 'CPU / RAM / Диск'], ['last_check', 'Проверка'],
]

function ImportDialog({ onClose, onDone }) {
  const [file, setFile] = useState(null)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const run = async (dryRun) => {
    setBusy(true)
    setError(null)
    try {
      const r = await api.upload('/api/hosts/import', file, { dry_run: dryRun })
      setResult(r)
      if (!dryRun && r.created) onDone(r.created)
    } catch (e) { setError(e) } finally { setBusy(false) }
  }
  return (
    <Modal title={t('Импорт хостов из CSV')} onClose={onClose} wide footer={
      <>
        <button className="btn" onClick={() => api.download('/api/hosts/import/template')}><Icon name="download" />{t('Шаблон CSV')}</button>
        <span style={{ flex: 1 }} />
        <button className="btn" disabled={!file || busy} onClick={() => run(true)}>{t('Проверить')}</button>
        <button className="btn btn-primary" disabled={!file || busy} onClick={() => run(false)}>{t('Импортировать')}</button>
      </>
    }>
      <p className="muted" style={{ marginTop: 0 }}>
        {t('Колонки:')} <code>name;ip_address;type;cpu;ram_gb;storage_gb;project;environment</code> {t('и необязательные')}
        {' '}<code>location;check_method;port;http_url</code>{t('. Разделитель «;» или «,», кодировка UTF-8 или Windows-1251. Файл импортируется целиком в одной транзакции: при ошибках в любой строке ничего не записывается.')}
      </p>
      <input type="file" accept=".csv,text/csv" className="input" style={{ paddingTop: 6 }}
        onChange={(e) => { setFile(e.target.files[0]); setResult(null) }} />
      <div style={{ marginTop: 14 }}><ErrorBox error={error} /></div>
      {result && (
        <div className="stack" style={{ marginTop: 10 }}>
          <div className={`alert ${result.errors.length ? 'alert-warn' : 'alert-ok'}`}>
            {t('Строк: {total}, корректных: {valid}, ошибок: {errors}.', { total: result.total, valid: result.valid, errors: result.errors.length })}{' '}
            {result.dry_run ? t('Проверка без записи.') : t('Добавлено хостов: {n}.', { n: result.created })}
          </div>
          {result.errors.length > 0 && (
            <div className="table-wrap card"><table className="table">
              <thead><tr><th>{t('Строка')}</th><th>{t('Ошибка')}</th></tr></thead>
              <tbody>{result.errors.map((e) => <tr key={e.line}><td>{e.line}</td><td>{e.error}</td></tr>)}</tbody>
            </table></div>
          )}
        </div>
      )}
    </Modal>
  )
}

function BulkEnvDialog({ ids, environments, onClose, onDone }) {
  const [env, setEnv] = useState(environments[0]?.id || '')
  return (
    <ConfirmDialog title={t('Перенос хостов в окружение')} danger={false} confirmText={t('Перенести')}
      text={
        <>
          {t('Выбрано хостов: {n}. Операция выполняется в одной транзакции.', { n: ids.length })}
          <select className="input" style={{ marginTop: 12 }} value={env} onChange={(e) => setEnv(Number(e.target.value))}>
            {environments.map((e) => <option key={e.id} value={e.id}>{e.name} — {e.title}</option>)}
          </select>
        </>
      }
      onClose={onClose}
      onConfirm={async () => {
        const r = await api.post('/api/hosts/bulk/environment', { host_ids: ids, environment_id: Number(env) })
        onDone(t('Перенесено хостов: {n}', { n: r.updated }))
      }} />
  )
}

export default function Hosts() {
  const { can } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState(params.get('search') || '')
  const [selected, setSelected] = useState([])
  const [dialog, setDialog] = useState(null)
  const [checking, setChecking] = useState(false)
  const debounced = useDebounced(search)

  const filters = {
    search: debounced || undefined,
    project_id: params.get('project_id') || undefined,
    environment_id: params.get('environment_id') || undefined,
    status: params.get('status') || undefined,
    sort: params.get('sort') || 'name',
    direction: params.get('direction') || 'asc',
    limit: LIMIT,
    offset: Number(params.get('offset') || 0),
  }
  const { data, error, loading, reload } = useApi('/api/hosts', filters, { refreshMs: 15000 })
  const projects = useApi('/api/projects')
  const envs = useApi('/api/environments')
  const editor = can('admin', 'devops')

  const setParam = (key, value) => {
    const next = new URLSearchParams(params)
    if (value === undefined || value === '' || value === null) next.delete(key)
    else next.set(key, value)
    if (key !== 'offset') next.delete('offset')
    setParams(next, { replace: true })
  }
  useEffect(() => { if ((params.get('search') || '') !== debounced) setParam('search', debounced) }, [debounced]) // eslint-disable-line
  useEffect(() => { setSelected([]) }, [data])

  const sortBy = (key) => {
    const next = new URLSearchParams(params)
    next.set('direction', filters.sort === key && filters.direction === 'asc' ? 'desc' : 'asc')
    next.set('sort', key)
    setParams(next, { replace: true })
  }
  const items = data?.items || []
  const allChecked = items.length > 0 && selected.length === items.length
  const toggle = (id) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]))
  const exportParams = { ...filters, limit: undefined, offset: undefined }

  const checkAll = async () => {
    setChecking(true)
    try {
      const r = await api.post('/api/hosts/check-all')
      const down = r.results.filter((x) => x.status !== 'UP').length
      toast(t('Проверено хостов: {n}, недоступно: {down}', { n: r.checked, down }))
      reload(true)
    } catch (e) { toast(e.message, 'error') } finally { setChecking(false) }
  }

  return (
    <>
      <div className="page-head">
        <div><h1>{t('Серверы и хосты')}</h1><p>{t('Поиск по имени или IP, фильтры по проекту, окружению и статусу.')}</p></div>
        <div className="actions">
          {editor && <button className="btn" onClick={checkAll} disabled={checking}><Icon name="refresh" />{checking ? t('Проверка…') : t('Проверить все')}</button>}
          <button className="btn" onClick={() => api.download('/api/hosts/export', { ...exportParams, fmt: 'csv' }).catch((e) => toast(e.message, 'error'))}><Icon name="download" />CSV</button>
          <button className="btn" onClick={() => api.download('/api/hosts/export', { ...exportParams, fmt: 'xlsx' }).catch((e) => toast(e.message, 'error'))}><Icon name="download" />XLSX</button>
          {editor && <button className="btn" onClick={() => setDialog('import')}><Icon name="upload" />{t('Импорт CSV')}</button>}
          {editor && <Link className="btn btn-primary" to="/hosts/new"><Icon name="plus" />{t('Добавить хост')}</Link>}
        </div>
      </div>
      <div className="card">
        <div className="toolbar">
          <div className="search">
            <Icon name="search" />
            <input className="input" placeholder={t('Имя хоста или IP-адрес…')} value={search} onChange={(e) => setSearch(e.target.value)} maxLength={100} />
          </div>
          <select className="input" value={params.get('project_id') || ''} onChange={(e) => setParam('project_id', e.target.value)}>
            <option value="">{t('Все проекты')}</option>
            {(projects.data || []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <select className="input" value={params.get('environment_id') || ''} onChange={(e) => setParam('environment_id', e.target.value)}>
            <option value="">{t('Все окружения')}</option>
            {(envs.data || []).map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
          </select>
          <select className="input" value={params.get('status') || ''} onChange={(e) => setParam('status', e.target.value)}>
            <option value="">{t('Любой статус')}</option>
            <option value="UP">{t('доступен')}</option><option value="DOWN">{t('недоступен')}</option><option value="UNKNOWN">{t('неизвестно')}</option>
          </select>
          {(params.toString() || search) && <button className="btn btn-ghost" onClick={() => { setSearch(''); setParams({}) }}>{t('Сбросить')}</button>}
        </div>
        {editor && selected.length > 0 && (
          <div className="toolbar" style={{ background: 'var(--accent-soft)' }}>
            <b>{t('Выбрано: {n}', { n: selected.length })}</b>
            <button className="btn btn-sm" onClick={() => setDialog('env')}><Icon name="layers" />{t('Сменить окружение')}</button>
            <button className="btn btn-sm btn-danger" onClick={() => setDialog('delete')}><Icon name="trash" />{t('Удалить')}</button>
          </div>
        )}
        <ErrorBox error={error} onRetry={reload} />
        {loading && !data ? <Spinner /> : items.length === 0 ? (
          <Empty icon="server" title={t('Хосты не найдены')}>{editor ? t('Измените условия поиска или добавьте новый хост.') : t('Измените условия поиска.')}</Empty>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead><tr>
                {editor && <th className="sel"><input type="checkbox" checked={allChecked} onChange={() => setSelected(allChecked ? [] : items.map((x) => x.id))} aria-label={t('Выбрать все')} /></th>}
                {COLUMNS.map(([key, title]) => (
                  <th key={key} className="sortable" onClick={() => sortBy(key)}>
                    {t(title)}{filters.sort === key ? (filters.direction === 'asc' ? ' ↑' : ' ↓') : ''}
                  </th>
                ))}
                <th>{t('Ответственный')}</th>
              </tr></thead>
              <tbody>
                {items.map((h) => (
                  <tr key={h.id} className="clickable" onClick={() => navigate(`/hosts/${h.id}`)}>
                    {editor && <td className="sel" onClick={(e) => e.stopPropagation()}><input type="checkbox" checked={selected.includes(h.id)} onChange={() => toggle(h.id)} /></td>}
                    <td><b>{h.name}</b><div className="mono faint">{h.ip_address}</div></td>
                    <td><StatusBadge status={h.status} />{!h.check_enabled && <div className="small faint">{t('проверка выключена')}</div>}</td>
                    <td>{h.project_name}</td>
                    <td><EnvTag name={h.environment_name} /></td>
                    <td className="small">{t(TYPE_TEXT[h.type])}</td>
                    <td className="small nowrap">{h.cpu} vCPU · {h.ram_gb} {t('ГБ')} · {h.storage_gb} {t('ГБ')}</td>
                    <td className="small nowrap">{fmtAgo(h.last_check_at)}<div className="faint">{fmtMs(h.last_response_ms)}</div></td>
                    <td className="small">{h.responsible_name || <span className="faint">{t('не назначен')}</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Pagination total={data?.total} limit={LIMIT} offset={filters.offset} onChange={(o) => setParam('offset', o)} />
      </div>
      {dialog === 'import' && <ImportDialog onClose={() => setDialog(null)} onDone={(n) => { toast(t('Импортировано хостов: {n}', { n })); reload() }} />}
      {dialog === 'env' && <BulkEnvDialog ids={selected} environments={envs.data || []} onClose={() => setDialog(null)} onDone={(m) => { toast(m); reload() }} />}
      {dialog === 'delete' && (
        <ConfirmDialog title={t('Удаление хостов')} onClose={() => setDialog(null)}
          text={t('Удалить выбранные хосты ({n})? Вместе с ними будут удалены история проверок и инциденты. Действие необратимо.', { n: selected.length })}
          onConfirm={async () => { const r = await api.post('/api/hosts/bulk/delete', { host_ids: selected }); toast(t('Удалено хостов: {n}', { n: r.deleted })); reload() }} />
      )}
    </>
  )
}