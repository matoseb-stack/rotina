package br.com.rotina.brisatv;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.provider.Settings;
import android.text.InputType;
import android.widget.EditText;
import android.widget.LinearLayout;

import org.json.JSONException;

import java.io.IOException;
import java.util.List;

/** Cidade do tempo, tela inicial e organização dos serviços. */
public class AjustesActivity extends Activity {
    private Prefs prefs;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        prefs = new Prefs(this);
        montar(0);
    }

    private void montar(int focar) {
        LinearLayout col = Ui.pagina(this, "Ajustes");
        int primeira = col.getChildCount();
        boolean inicial = ehTelaInicial(this);
        col.addView(Ui.opcao(this, "Cidade da previsão do tempo", prefs.cidade(), this::pedirCidade));
        col.addView(Ui.opcao(this, "Usar como tela inicial: " + (inicial ? "ligado" : "desligado"),
                inicial ? "Se o aparelho perguntar, escolha Brisa TV e \"Sempre\""
                        : "Abre a Brisa TV ao ligar e no botão Início, se o aparelho permitir",
                () -> {
                    definirTelaInicial(!ehTelaInicial(this));
                    montar(1);
                }));
        col.addView(Ui.opcao(this, "Restaurar serviços",
                "Traz de volta os instalados que você escondeu e a ordem original", () -> {
                    prefs.restaurarServicos();
                    Apps.aviso(this, "Serviços restaurados.");
                }));
        col.addView(Ui.opcao(this, "Verificar aparelho", "Procura causas comuns de travamento e de app que não abre",
                () -> startActivity(new Intent(this, VerificarActivity.class))));
        col.addView(Ui.opcao(this, "Novidades", "O que mudou em cada versão",
                () -> startActivity(new Intent(this, NovidadesActivity.class))));
        col.addView(Ui.opcao(this, "Configurações do aparelho", "Wi-Fi, som, imagem e controle", () -> {
            if (!Apps.iniciar(this, new Intent(Settings.ACTION_SETTINGS))) {
                Apps.aviso(this, "Abra as configurações pelo menu do aparelho.");
            }
        }));
        Ui.focar(col.getChildAt(primeira + focar));
    }

    private static ComponentName alias(Context c) {
        return new ComponentName(c, "br.com.rotina.brisatv.TelaInicial");
    }

    static boolean ehTelaInicial(Context c) {
        return c.getPackageManager().getComponentEnabledSetting(alias(c))
                == PackageManager.COMPONENT_ENABLED_STATE_ENABLED;
    }

    private void definirTelaInicial(boolean ligar) {
        getPackageManager().setComponentEnabledSetting(alias(this),
                ligar ? PackageManager.COMPONENT_ENABLED_STATE_ENABLED
                        : PackageManager.COMPONENT_ENABLED_STATE_DISABLED,
                PackageManager.DONT_KILL_APP);
    }

    private void pedirCidade() {
        EditText campo = new EditText(this);
        campo.setHint("Digite o nome da cidade");
        campo.setSingleLine(true);
        campo.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_WORDS);
        LinearLayout caixa = new LinearLayout(this);
        caixa.setPadding(Ui.dp(this, 20), Ui.dp(this, 8), Ui.dp(this, 20), 0);
        caixa.addView(campo, new LinearLayout.LayoutParams(-1, -2));
        new AlertDialog.Builder(this)
                .setTitle("Cidade da previsão do tempo")
                .setView(caixa)
                .setPositiveButton("Buscar", (d, n) -> buscar(campo.getText().toString().trim()))
                .setNegativeButton("Cancelar", null)
                .show();
    }

    private void buscar(String nome) {
        if (nome.isEmpty()) return;
        new Thread(() -> {
            List<Dados.Cidade> achadas = null;
            try {
                achadas = Dados.lerCidades(Dados.baixar(Dados.urlCidades(nome)));
            } catch (IOException | JSONException ignorado) {
                // achadas fica null: avisa que não deu para buscar.
            }
            List<Dados.Cidade> lista = achadas;
            runOnUiThread(() -> {
                if (!isFinishing()) escolher(nome, lista);
            });
        }).start();
    }

    private void escolher(String nome, List<Dados.Cidade> lista) {
        if (lista == null) {
            Apps.aviso(this, "Não consegui buscar. Confira a internet e tente de novo.");
            return;
        }
        if (lista.isEmpty()) {
            Apps.aviso(this, "Nenhuma cidade encontrada com \"" + nome + "\".");
            return;
        }
        String[] nomes = new String[lista.size()];
        for (int n = 0; n < nomes.length; n++) nomes[n] = lista.get(n).nome + " (" + lista.get(n).detalhe + ")";
        new AlertDialog.Builder(this)
                .setTitle("Qual delas?")
                .setItems(nomes, (d, n) -> {
                    Dados.Cidade c = lista.get(n);
                    prefs.definirCidade(c.nome, c.lat, c.lon);
                    montar(0);
                })
                .show();
    }
}
