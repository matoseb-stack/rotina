import { useEffect, useRef, useState, type ChangeEvent } from 'react'
import { ErroTraducao, traduzirEpub } from '../lib/epub'

type Estado =
  | { fase: 'inicio'; erro?: string }
  | { fase: 'traduzindo'; nome: string; fracao: number }
  | { fase: 'pronto'; livro: File; url: string; recusados: number }

/** Mantém a tela acesa: com ela bloqueada, o celular pausa a página. */
function useTelaAcesa(ativa: boolean) {
  useEffect(() => {
    if (!ativa || !('wakeLock' in navigator)) return
    let trava: WakeLockSentinel | undefined
    let encerrado = false
    const pedir = async () => {
      if (document.visibilityState !== 'visible') return
      try {
        trava = await navigator.wakeLock.request('screen')
        if (encerrado) void trava.release()
      } catch {
        // Bateria fraca ou não permitido: a tradução continua com a tela ligada.
      }
    }
    void pedir()
    document.addEventListener('visibilitychange', pedir)
    return () => {
      encerrado = true
      document.removeEventListener('visibilitychange', pedir)
      void trava?.release()
    }
  }, [ativa])
}

export function Tradutor() {
  const [estado, setEstado] = useState<Estado>({ fase: 'inicio' })
  const controle = useRef<AbortController>(null)
  useTelaAcesa(estado.fase === 'traduzindo')

  useEffect(() => () => controle.current?.abort(), [])
  useEffect(() => {
    if (estado.fase === 'pronto') return () => URL.revokeObjectURL(estado.url)
  }, [estado])

  const escolher = async (e: ChangeEvent<HTMLInputElement>) => {
    const arquivo = e.target.files?.[0]
    e.target.value = ''
    if (!arquivo) return
    const { signal } = (controle.current = new AbortController())
    setEstado({ fase: 'traduzindo', nome: arquivo.name, fracao: 0 })
    try {
      const { livro, recusados } = await traduzirEpub(arquivo, {
        sinal: signal,
        progresso: (fracao) => setEstado({ fase: 'traduzindo', nome: arquivo.name, fracao }),
      })
      setEstado({ fase: 'pronto', livro, url: URL.createObjectURL(livro), recusados })
    } catch (erro) {
      if (signal.aborted) return
      console.error(erro)
      setEstado({
        fase: 'inicio',
        erro: erro instanceof ErroTraducao ? erro.message : 'Algo deu errado ao traduzir este livro.',
      })
    }
  }

  const cancelar = () => {
    controle.current?.abort()
    setEstado({ fase: 'inicio' })
  }

  const compartilhar = async (livro: File) => {
    try {
      await navigator.share({ files: [livro] })
    } catch {
      // A pessoa fechou o menu; o botão de baixar continua disponível.
    }
  }

  const porcento = estado.fase === 'traduzindo' ? Math.floor(estado.fracao * 100) : 0

  return (
    <div className="container page tradutor">
      <h1 className="page-title">Tradutor de EPUB</h1>
      <p className="muted">Escolha um livro em inglês e receba a versão em português.</p>

      <section className="card" aria-live="polite">
        {estado.fase === 'inicio' && (
          <>
            {estado.erro && (
              <p className="tradutor-erro" role="alert">
                {estado.erro}
              </p>
            )}
            <label className="btn btn-primary btn-lg tradutor-escolher">
              Escolher livro
              <input
                type="file"
                accept=".epub,application/epub+zip"
                className="visually-hidden"
                onChange={escolher}
              />
            </label>
            <p className="muted">
              Um romance leva alguns minutos. Se parar no meio, escolha o mesmo livro e a tradução continua.
            </p>
          </>
        )}

        {estado.fase === 'traduzindo' && (
          <>
            <h2 className="card-title">Traduzindo… {porcento}%</h2>
            <progress className="tradutor-barra" max={100} value={porcento} aria-label="Progresso da tradução" />
            <p className="muted tradutor-nome">{estado.nome}</p>
            <p>Deixe esta página aberta até terminar.</p>
            <button type="button" className="btn btn-outline" onClick={cancelar}>
              Parar
            </button>
          </>
        )}

        {estado.fase === 'pronto' && (
          <>
            <h2 className="card-title">Livro traduzido</h2>
            <p className="muted tradutor-nome">{estado.livro.name}</p>
            {estado.recusados > 0 && <p>{estado.recusados} trecho(s) ficaram em inglês.</p>}
            <div className="tradutor-acoes">
              {navigator.canShare?.({ files: [estado.livro] }) && (
                <button type="button" className="btn btn-primary btn-lg" onClick={() => compartilhar(estado.livro)}>
                  Abrir ou compartilhar
                </button>
              )}
              <a className="btn btn-outline btn-lg" href={estado.url} download={estado.livro.name}>
                Baixar
              </a>
            </div>
            <button type="button" className="btn btn-ghost" onClick={() => setEstado({ fase: 'inicio' })}>
              Traduzir outro livro
            </button>
          </>
        )}
      </section>

      <p className="muted">
        O texto do livro é enviado ao Google Tradutor. Livros com proteção contra cópia (DRM) não podem ser traduzidos.
      </p>
    </div>
  )
}
