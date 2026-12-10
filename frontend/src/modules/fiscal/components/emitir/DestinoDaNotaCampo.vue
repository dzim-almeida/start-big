<script setup lang="ts">
/**
 * @component DestinoDaNotaCampo
 * @description "A mercadoria foi enviada ou retirada na loja?" na conferência da
 * NF-e, só quando o cliente é de outro estado.
 *
 * É a resposta que separa o CFOP 6xxx do 5xxx. Quem decide o CFOP é o backend,
 * que devolve a prévia nova.
 */
import { Store, Truck } from 'lucide-vue-next';

import type { EmissaoPreviewDestino } from '../../types/fiscal.types';

const props = defineProps<{
  destino: EmissaoPreviewDestino;
  disabled?: boolean;
}>();

const emit = defineEmits<{ (e: 'escolheu', enviada: boolean): void }>();

const opcoes = [
  { enviada: true, icone: Truck, titulo: 'Enviada para o cliente', dica: 'Venda para fora do estado (CFOP 6)' },
  { enviada: false, icone: Store, titulo: 'Retirada na loja', dica: 'Venda dentro do estado (CFOP 5)' },
];

function escolher(enviada: boolean) {
  if (props.disabled || enviada === props.destino.enviada) return;
  emit('escolheu', enviada);
}
</script>

<template>
  <div class="rounded-xl border border-zinc-200 bg-white overflow-hidden" data-destino-da-nota>
    <div class="flex items-center gap-2 px-4 py-2.5 bg-zinc-50 border-b border-zinc-100">
      <Truck :size="14" class="text-zinc-400" />
      <h4 class="text-xs font-semibold uppercase tracking-wider text-zinc-500">Destino da mercadoria</h4>
    </div>
    <div class="p-4 space-y-3">
      <p id="destino-da-nota-pergunta" class="text-xs text-zinc-700">
        O cliente é de <strong>{{ destino.uf_cliente }}</strong> e a loja é de
        <strong>{{ destino.uf_loja }}</strong>. A mercadoria foi enviada ou retirada na loja?
      </p>
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3" role="radiogroup" aria-labelledby="destino-da-nota-pergunta">
        <button
          v-for="opcao in opcoes"
          :key="opcao.titulo"
          type="button"
          role="radio"
          :aria-checked="opcao.enviada === destino.enviada"
          :disabled="disabled"
          :data-enviada="opcao.enviada"
          class="flex items-center gap-3 rounded-lg border px-3 py-2.5 text-left transition-colors cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
          :class="opcao.enviada === destino.enviada
            ? 'border-brand-primary bg-brand-primary/5'
            : 'border-zinc-200 hover:bg-zinc-50'"
          @click="escolher(opcao.enviada)"
        >
          <component
            :is="opcao.icone"
            :size="16"
            class="shrink-0"
            :class="opcao.enviada === destino.enviada ? 'text-brand-primary' : 'text-zinc-400'"
          />
          <span>
            <span class="block text-xs font-semibold text-zinc-800">{{ opcao.titulo }}</span>
            <span class="block text-[11px] text-zinc-500">{{ opcao.dica }}</span>
          </span>
        </button>
      </div>
    </div>
  </div>
</template>
