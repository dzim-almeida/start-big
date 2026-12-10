/**
 * "Enviada ou retirada na loja?": a resposta que separa o CFOP 6xxx do 5xxx.
 */
import { mount } from '@vue/test-utils';
import { describe, expect, it } from 'vitest';

import DestinoDaNotaCampo from '../DestinoDaNotaCampo.vue';

const montar = (enviada: boolean, disabled = false) =>
  mount(DestinoDaNotaCampo, { props: { destino: { uf_cliente: 'PI', uf_loja: 'CE', enviada }, disabled } });

describe('DestinoDaNotaCampo', () => {
  it('mostra os dois estados e marca a escolha da prévia', () => {
    const wrapper = montar(false);
    expect(wrapper.text()).toContain('PI');
    expect(wrapper.text()).toContain('CE');
    expect(wrapper.find('[data-enviada="false"]').attributes('aria-checked')).toBe('true');
    expect(wrapper.find('[data-enviada="true"]').attributes('aria-checked')).toBe('false');
  });

  it('escolher a outra opção avisa; clicar na atual não', async () => {
    const wrapper = montar(false);
    await wrapper.find('[data-enviada="false"]').trigger('click');
    expect(wrapper.emitted('escolheu')).toBeUndefined();
    await wrapper.find('[data-enviada="true"]').trigger('click');
    expect(wrapper.emitted('escolheu')).toEqual([[true]]);
  });

  it('travado enquanto a prévia recalcula', async () => {
    const wrapper = montar(false, true);
    await wrapper.find('[data-enviada="true"]').trigger('click');
    expect(wrapper.emitted('escolheu')).toBeUndefined();
  });
});
