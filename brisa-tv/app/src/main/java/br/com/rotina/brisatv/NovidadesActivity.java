package br.com.rotina.brisatv;

import android.app.Activity;
import android.os.Bundle;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Histórico de versões dentro do app. Versão nova entra no começo da lista. */
public class NovidadesActivity extends Activity {
    static final String[][] VERSOES = {
            {"Versão 1.3", "21 de dezembro de 2026",
                    "Tela inicial só com YouTube e Nuvio, em cartões grandes",
                    "Os outros aparecem sozinhos depois de instalados pelo botão Baixar apps"},
            {"Versão 1.2", "21 de dezembro de 2026",
                    "Nuvio na tela inicial, com instalação oficial",
                    "Baixar apps: busca na Play Store, sugestões para TV e instalação por link"},
            {"Versão 1.1", "21 de dezembro de 2026",
                    "Logotipos no lugar dos nomes, com o YouTube em destaque",
                    "YouTube sem app: abre a versão de TV do site, com setas, OK e Voltar",
                    "Outros streamings pelo site, com ponteiro movido pelas setas",
                    "Segure OK em um logotipo para trocar entre app e site ou corrigir o app",
                    "Verificar aparelho, em Ajustes, procura as causas comuns de erro"},
            {"Versão 1.0", "21 de dezembro de 2026",
                    "Tela inicial com 10 serviços: YouTube, Prime Video, Netflix e outros",
                    "Relógio, data, previsão do tempo, Ibovespa e dólar",
                    "Painel de investimentos na TV",
                    "Segure OK em um serviço para mover ou esconder",
                    "Opção de usar a Brisa TV como tela inicial do aparelho"},
    };

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout col = Ui.pagina(this, "Novidades");
        for (String[] v : VERSOES) {
            TextView t = Ui.texto(this, v[0], 21, Ui.FOCO);
            t.setTypeface(Ui.medio());
            col.addView(t);
            col.addView(Ui.texto(this, v[1], 14, Ui.SUAVE));
            for (int n = 2; n < v.length; n++) {
                TextView item = Ui.texto(this, "•  " + v[n], 18, Ui.CLARO);
                item.setPadding(0, Ui.dp(this, 10), 0, 0);
                col.addView(item);
            }
            col.addView(new android.view.View(this), new LinearLayout.LayoutParams(1, Ui.dp(this, 28)));
        }
        // Sem itens clicáveis, a própria rolagem recebe o controle.
        ((android.view.View) col.getParent()).setFocusable(true);
        Ui.focar((android.view.View) col.getParent());
    }
}
