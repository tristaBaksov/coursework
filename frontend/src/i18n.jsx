import { createContext, useContext, useEffect, useState } from 'react'
import { EN } from './i18n/en'

const LANG_KEY = 'hm_lang'
let current = localStorage.getItem(LANG_KEY) === 'en' ? 'en' : 'ru'

export const getLang = () => current

export function t(text, params) {
  let s = current === 'en' ? (EN[text] ?? text) : text
  if (params) {
    for (const [k, v] of Object.entries(params)) s = s.replaceAll(`{${k}}`, String(v))
  }
  return s
}

const I18nContext = createContext({ lang: current, setLang: () => {}, t })

export function I18nProvider({ children }) {
  const [lang, setLangState] = useState(current)
  const setLang = (l) => {
    current = l === 'en' ? 'en' : 'ru'
    localStorage.setItem(LANG_KEY, current)
    document.documentElement.lang = current
    setLangState(current)
  }
  useEffect(() => { document.documentElement.lang = current }, [])
  return <I18nContext.Provider value={{ lang, setLang, t }}>{children}</I18nContext.Provider>
}

export const useI18n = () => useContext(I18nContext)

export function LangSwitch() {
  const { lang, setLang } = useI18n()
  return (
    <div className="lang-switch" role="group" aria-label={t('Язык интерфейса')}>
      <button className={lang === 'ru' ? 'active' : ''} onClick={() => setLang('ru')}>RU</button>
      <button className={lang === 'en' ? 'active' : ''} onClick={() => setLang('en')}>EN</button>
    </div>
  )
}