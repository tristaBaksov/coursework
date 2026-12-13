import { Link } from 'react-router-dom'
import { t } from '../i18n'

const TEXTS = {
  401: ['Требуется вход', 'Сессия истекла или вы не вошли в систему. Войдите, чтобы продолжить работу.', '/signin', 'Войти'],
  403: ['Доступ запрещён', 'У вашей роли нет прав на этот раздел. Если доступ нужен для работы, обратитесь к администратору.', '/', 'На дашборд'],
  404: ['Страница не найдена', 'Такой страницы нет или она была перемещена. Проверьте адрес или вернитесь на главную.', '/', 'На главную'],
}

export function ErrorPage({ code = 404 }) {
  const [title, text, link, label] = TEXTS[code] || TEXTS[404]
  return (
    <div className="error-page">
      <div>
        <div className="code">{code}</div>
        <h1>{t(title)}</h1>
        <p>{t(text)}</p>
        <Link className="btn btn-primary" to={link}>{t(label)}</Link>
      </div>
    </div>
  )
}