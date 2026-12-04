import { computed, unref, type MaybeRef } from 'vue';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/vue-query';
import type { AxiosError } from 'axios';

import { useToast } from '@/shared/composables/useToast';
import { getErrorMessage } from '@/shared/utils/error.utils';
import type { ApiError } from '@/shared/types/axios.types';

import { nfseService } from '../services/nfse.service';
import { fiscalKeys, FISCAL_REFETCH_INTERVAL, FISCAL_STALE_TIME } from '../constants/fiscal.constants';
import type { EmissaoResponse, NfseAvulsaRequest } from '../types/fiscal.types';
import { CODIGO_NOTA_REPETIDA, codigoDoErro } from '../utils/notaRepetida';

/**
 * A aba NFS-e: a lista e as três ações (emitir, consultar, cancelar).
 *
 * A lista se atualiza sozinha enquanto houver nota em PROCESSANDO: o backend
 * já consulta em segundo plano (o mesmo polling da NF-e), e sem isto a tela só
 * mostraria a autorização depois de alguém recarregar.
 */
export function useNfseDocumentosQuery(buscar: MaybeRef<string> = '') {
  const query = useQuery({
    // Debaixo de `nfseDocumentos()`: a invalidação depois de emitir/cancelar
    // continua alcançando a lista, com ou sem busca.
    queryKey: computed(() => [...fiscalKeys.nfseDocumentos(), 'lista', unref(buscar).trim()] as const),
    queryFn: () => nfseService.listarDocumentos(unref(buscar)),
    placeholderData: keepPreviousData,
    refetchInterval: (q) =>
      (q.state.data ?? []).some((d) => d.status === 'PROCESSANDO') ? 5_000 : false,
  });
  const documentos = computed(() => query.data.value ?? []);
  return { ...query, documentos };
}

/** Os cards da aba NFS-e (M4): pendentes, autorizadas, rejeitadas, canceladas. */
export function useNfseResumoQuery() {
  return useQuery({
    queryKey: fiscalKeys.nfseResumo(),
    queryFn: () => nfseService.obterResumo(),
    staleTime: FISCAL_STALE_TIME,
    refetchInterval: FISCAL_REFETCH_INTERVAL,
    placeholderData: keepPreviousData,
  });
}

/** A barra "Saúde Fiscal" da aba NFS-e (M4). Recarrega ao voltar para a tela. */
export function useNfseSaudeQuery() {
  return useQuery({
    queryKey: fiscalKeys.nfseSaude(),
    queryFn: () => nfseService.obterSaude(),
    staleTime: 30_000,
    refetchOnWindowFocus: true,
  });
}

/** Toast pelo desfecho: autorizada não é igual a rejeitada nem a "sem retorno". */
function avisarDesfecho(toast: ReturnType<typeof useToast>, r: EmissaoResponse) {
  if (r.status === 'AUTORIZADA') toast.success('NFS-e autorizada.');
  else if (r.status === 'PROCESSANDO') toast.info('NFS-e enviada. A autorização aparece aqui em instantes.');
  else if (r.status === 'CANCELADA') toast.success('NFS-e cancelada.');
  else toast.error(r.mensagem || `NFS-e ${r.status.toLowerCase()}.`);
}

/** Reexportados: o modal da NFS-e já os importava daqui. */
export { CODIGO_NOTA_REPETIDA, codigoDoErro };

function useNfseMutation<T>(fn: (v: T) => Promise<EmissaoResponse>) {
  const toast = useToast();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (r) => {
      avisarDesfecho(toast, r);
      queryClient.invalidateQueries({ queryKey: fiscalKeys.nfseDocumentos() });
      queryClient.invalidateQueries({ queryKey: fiscalKeys.franquia() });
    },
    onError: (error) => {
      // A nota repetida não é erro para toast: o modal pergunta ao operador.
      if (codigoDoErro(error) === CODIGO_NOTA_REPETIDA) return;
      toast.error(getErrorMessage(error as AxiosError<ApiError>));
    },
  });
}

export const useNfseEmitirMutation = () =>
  useNfseMutation(
    ({ numeroOs, confirmar = false, codigo }: { numeroOs: string; confirmar?: boolean; codigo?: string }) =>
      nfseService.emitirOs(numeroOs, confirmar, codigo),
  );

export const useNfseEmitirAvulsaMutation = () =>
  useNfseMutation(({ dados, confirmar = false }: { dados: NfseAvulsaRequest; confirmar?: boolean }) =>
    nfseService.emitirAvulsa(dados, confirmar),
  );

export const useNfseConsultarMutation = () => useNfseMutation((id: number) => nfseService.consultar(id));

export const useNfseTentarDeNovoMutation = () =>
  useNfseMutation(({ id, confirmar = false }: { id: number; confirmar?: boolean }) =>
    nfseService.tentarDeNovo(id, confirmar),
  );

export const useNfseSubstituirMutation = () =>
  useNfseMutation(({ id, motivo, descricao, confirmar = false }: {
    id: number; motivo: string; descricao: string; confirmar?: boolean;
  }) => nfseService.substituir(id, motivo, descricao, confirmar));

export const useNfseCancelarMutation = () =>
  useNfseMutation(({ id, justificativa }: { id: number; justificativa: string }) =>
    nfseService.cancelar(id, justificativa),
  );
