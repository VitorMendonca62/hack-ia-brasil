export type TipoRegistro = 'evolucao' | 'enfermagem' | 'prescricao' | 'exame' | 'nutricao' | 'passagem'

export interface Fonte {
  registro_id: string
  trecho: string
}

export interface Ponto {
  texto: string
  fontes: Fonte[]
}

export interface NotaIPASS {
  gravidade_geral: 'estavel' | 'atencao' | 'instavel'
  resumo: string
  pontos: Ponto[]
  acoes: Ponto[]
  contingencias: string
  sintese_receptor: string
}

export interface Paciente {
  id: string
  leito: number
  nome: string
  idade: number
  motivo_internacao: string
  dia_internacao: number
}

export interface NovoRegistro {
  tipo: TipoRegistro
  dia: number
  hora: string
  autor: string
  texto: string
  status?: 'rascunho' | 'assinado' | null
  nota?: NotaIPASS | null
}

export interface Registro extends NovoRegistro {
  id: string
  status: 'rascunho' | 'assinado' | null
  nota: NotaIPASS | null
}

export interface Prontuario {
  paciente: Paciente
  registros: Registro[]
}

export interface Enfermeiro {
  id: string
  nome: string
  turno: 'dia' | 'noite'
  leitos: string[]
}

export interface PassagemPaciente {
  paciente_id: string
  registro_id: string
  mencionado_no_audio: boolean
}

export interface Passagem {
  id: string
  de: string
  para: string
  criada_em: string
  transcricao: string
  pacientes: PassagemPaciente[]
  status: 'rascunho' | 'entregue' | 'ciente'
  ciente_em: string | null
}

export interface AcaoVoz {
  tool: string
  argumentos: Record<string, unknown>
  resultado: string
}

export interface RespostaVoz {
  transcricao: string
  resposta: string
  acoes: AcaoVoz[]
  fontes: Fonte[]
  registros: Registro[]
  passagem: Passagem | null
}

export type ModoVoz = 'passagem' | null

export interface PedidoVoz {
  enfermeiro_id: string
  paciente_id?: string | null
  modo?: ModoVoz
}
