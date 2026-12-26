import { ref, computed, watch } from 'vue';

import { useCustomerQueryAll, useCustomerStatsQuery } from './request/useCustomerGet.queries';

import type {
  ClienteFormatted,
  CustomersTypes,
} from '../types/clientes.types';

import type { CustomerUnionReadSchemaDataType } from '@/shared/schemas/customer/customer.schema';
import { isCustomerPF } from '@/shared/schemas/customer/customer.schema';
import { getInitials } from '@/shared/utils/string.utils';

// ── Helpers ────────────────────────────────────────────────────────────────

function formatCustomer(customer: CustomerUnionReadSchemaDataType): ClienteFormatted {
  const name = isCustomerPF(customer) ? customer.nome : customer.nome_fantasia || customer.razao_social;
  const doc = isCustomerPF(customer) ? customer.cpf : customer.cnpj;

  return {
    ...customer,
    displayName: name || 'Sem Nome',
    displayDoc: doc || '',
    displayPhone: customer.celular || customer.telefone || '',
    initial: getInitials(name || ''),
    sortName: (name || '').toLowerCase(),
  } as ClienteFormatted;
}

// ── Composable ─────────────────────────────────────────────────────────────

/**
 * O servidor já devolve só os desativados (`only_inactive`). A página cheia
 * fica para o terminal atualizado antes do servidor: a versão antiga ignora o
 * parâmetro, devolve TODOS, e o recorte volta a acontecer aqui. 100 é o teto.
 */
const LIMITE_GARIMPO_INATIVOS = 100;

export function useCustomers() {
  const {
    searchQuery,
    customers: rawCustomers,
    onlyActive,
    tipo,
    pageLimit,
    totalPages,
    totalItems,
    currentPage,
    isLoading,
    setPage,
  } = useCustomerQueryAll();

  const activeFilterTipo = ref<CustomersTypes>(null);

  /**
   * O filtro da tela decide o que pedir ao servidor.
   *
   * Antes ele era só local, e "Desativado" procurava inativos numa lista da qual
   * o servidor já tinha removido todos os inativos — não tinha como dar
   * resultado nenhum. Um cliente desativado sumia da interface para sempre, sem
   * caminho de volta.
   */
  watch(
    activeFilterTipo,
    (filtro) => {
      const garimpandoInativos = filtro === 'inactive';
      onlyActive.value = !garimpandoInativos;
      tipo.value = filtro === 'PF' || filtro === 'PJ' ? filtro : undefined;
      pageLimit.value = garimpandoInativos ? LIMITE_GARIMPO_INATIVOS : undefined;
    },
    { immediate: true },
  );

  const filteredCustomers = computed<ClienteFormatted[]>(() => {
    let result = rawCustomers.value;

    if (activeFilterTipo.value !== null) {
      result = result.filter((c) => {
        if (activeFilterTipo.value === 'active') return c.ativo;
        if (activeFilterTipo.value === 'inactive') return !c.ativo;
        return c.tipo === activeFilterTipo.value;
      });
    }

    return result
      .map(formatCustomer)
      .sort((a, b) => a.sortName.localeCompare(b.sortName, 'pt-BR'));
  });

  // Vem do servidor: a lista daqui é só uma página (20), contar nela dava 20
  // para qualquer loja com mais clientes que isso. Fica `undefined` enquanto
  // carrega ou se o servidor for de versão antiga, sem a rota.
  const { data: stats } = useCustomerStatsQuery();

  return {
    customers: filteredCustomers,
    stats,
    searchQuery,
    activeFilterTipo,
    isLoading,
    currentPage,
    totalPages,
    totalItems,
    setPage,
  };
}
