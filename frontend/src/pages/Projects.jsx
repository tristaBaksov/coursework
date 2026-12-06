import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import Icon from '../components/Icon'
import { ConfirmDialog, Empty, EnvTag, ErrorBox, Field, Modal, Spinner, useToast } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../hooks/useAuth'

function ProjectDialog({ project, onClose, onDone }) {
  const [form, setForm] = useState({ name: project?.name || '', description: project?.description || '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const save = async () => {
    if (!form.name.trim()) { setError(new Error('Укажите название проекта')); return }
    setBusy(true)
    try {
      const body = { name: form.name.trim(), description: form.description.trim() || null }
      const saved = project ? await api.put(`/api/projects/${project.id}`, body) : await api.post('/api/projects', body)
      onDone(saved)
    } catch (e) { setError(e); setBusy(false) }
  }
  return (
    <Modal title={project ? 'Редактирование проекта' : 'Новый проект'} onClose={onClose} footer={
      <><button className="btn" onClick={onClose}>Отмена</button><button className="btn btn-primary" onClick={save} disabled={busy}>Сохранить</button></>
    }>
      <div className="stack">
        <Field label="Название *"><input className="input" value={form.name} maxLength={100} autoFocus onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
        <Field label="Описание"><textarea className="input" value={form.description} maxLength={2000} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        <ErrorBox error={error} />
      </div>
    </Modal>
  )
}

function MembersDialog({ project, onClose, onDone }) {
  const users = useApi('/api/users')
  const details = useApi(`/api/projects/${project.id}`)
  const [chosen, setChosen] = useState(null)
  const [error, setError] = useState(null)
  const current = chosen ?? (details.data?.members || []).map((m) => m.id)
  const toggle = (id) => setChosen(current.includes(id) ? current.filter((x) => x !== id) : [...current, id])
  const save = async () => {
    try {
      await api.put(`/api/projects/${project.id}/members`, { user_ids: current })
      onDone()
    } catch (e) { setError(e) }
  }
  const list = (users.data || []).filter((u) => u.role !== 'admin')
  return (
    <Modal title={`Доступ к проекту «${project.name}»`} onClose={onClose} footer={
      <><button className="btn" onClick={onClose}>Отмена</button><button className="btn btn-primary" onClick={save}>Сохранить</button></>
    }>
      <p className="muted" style={{ marginTop: 0 }}>Отмеченные пользователи видят хосты проекта. DevOps-инженеры также могут их изменять. Администраторы имеют доступ ко всем проектам.</p>
      {users.loading || details.loading ? <Spinner /> : (
        <div className="stack" style={{ gap: 8 }}>
          {list.map((u) => (
            <label key={u.id} className="checkbox">
              <input type="checkbox" checked={current.includes(u.id)} onChange={() => toggle(u.id)} />
              {u.full_name} <span className="faint">({u.login}, {u.role_title}){u.is_blocked ? ' — заблокирован' : ''}</span>
            </label>
          ))}
        </div>
      )}
      <div style={{ marginTop: 12 }}><ErrorBox error={error} /></div>
    </Modal>
  )
}

export default function Projects() {
  const { can } = useAuth()
  const toast = useToast()
  const { data, error, loading, reload } = useApi('/api/projects')
  const envs = useApi('/api/environments')
  const [dialog, setDialog] = useState(null)
  const admin = can('admin')

  return (
    <>
      <div className="page-head">
        <div><h1>Проекты и окружения</h1><p>Группировка инфраструктуры по бизнес-проектам и средам функционирования.</p></div>
        {admin && <button className="btn btn-primary" onClick={() => setDialog({ type: 'edit' })}><Icon name="plus" />Создать проект</button>}
      </div>
      <h2 style={{ marginBottom: 12 }}>Окружения</h2>
      <div className="grid grid-3" style={{ marginBottom: 24 }}>
        {(envs.data || []).map((e) => (
          <Link key={e.id} to={`/hosts?environment_id=${e.id}`} className="card stat" style={{ color: 'inherit', textDecoration: 'none' }}>
            <div className="stat-icon tone-accent"><Icon name="layers" /></div>
            <div><div className="row"><EnvTag name={e.name} /><span className="muted">{e.title}</span></div>
              <div className="label">Хостов: <b>{e.hosts_total}</b></div></div>
          </Link>
        ))}
      </div>
      <h2 style={{ marginBottom: 12 }}>Проекты</h2>
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? <Spinner /> : !data?.length ? (
        <div className="card"><Empty icon="folder" title="Нет доступных проектов">Обратитесь к администратору за доступом.</Empty></div>
      ) : (
        <div className="grid grid-2">
          {data.map((p) => (
            <div key={p.id} className="card card-pad">
              <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div><h2>{p.name}</h2><p className="muted small" style={{ margin: '6px 0 0' }}>{p.description || 'Без описания'}</p></div>
                {p.hosts_down > 0 && <span className="status DOWN">{p.hosts_down} недоступно</span>}
              </div>
              <div className="row small muted" style={{ margin: '14px 0' }}>
                <span><Icon name="server" size={14} /> Хостов: <b>{p.hosts_total}</b></span>
                <span><Icon name="users" size={14} /> Участников: <b>{p.members_total}</b></span>
              </div>
              <div className="actions">
                <Link className="btn btn-sm" to={`/hosts?project_id=${p.id}`}>Хосты проекта</Link>
                {admin && <button className="btn btn-sm" onClick={() => setDialog({ type: 'members', project: p })}><Icon name="users" />Доступ</button>}
                {admin && <button className="btn btn-sm" onClick={() => setDialog({ type: 'edit', project: p })}><Icon name="edit" />Изменить</button>}
                {admin && <button className="btn btn-sm btn-ghost" onClick={() => setDialog({ type: 'delete', project: p })}><Icon name="trash" />Удалить</button>}
              </div>
            </div>
          ))}
        </div>
      )}
      {dialog?.type === 'edit' && <ProjectDialog project={dialog.project} onClose={() => setDialog(null)} onDone={() => { setDialog(null); toast('Проект сохранён'); reload() }} />}
      {dialog?.type === 'members' && <MembersDialog project={dialog.project} onClose={() => setDialog(null)} onDone={() => { setDialog(null); toast('Доступ к проекту обновлён'); reload() }} />}
      {dialog?.type === 'delete' && (
        <ConfirmDialog title="Удаление проекта" onClose={() => setDialog(null)}
          text={`Удалить проект «${dialog.project.name}»? Удалить можно только проект без хостов.`}
          onConfirm={async () => { await api.del(`/api/projects/${dialog.project.id}`); toast('Проект удалён'); reload() }} />
      )}
    </>
  )
}
