package br.com.rotina.brisatv;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.os.Bundle;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** O Painel de Investimentos do Rotina, em tela cheia. */
public class PainelActivity extends Activity {
    private WebView web;

    @Override
    @SuppressLint("SetJavaScriptEnabled") // Só abre a página do próprio projeto.
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        try {
            web = new WebView(this);
        } catch (RuntimeException e) {
            // Alguns aparelhos de TV vêm sem o WebView do Android.
            Apps.aviso(this, "Este aparelho não consegue abrir páginas da internet.");
            finish();
            return;
        }
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.setBackgroundColor(0xFF071519);
        web.setWebViewClient(new WebViewClient() {
            @Override
            @SuppressWarnings("deprecation")
            public boolean shouldOverrideUrlLoading(WebView v, String url) {
                return !url.startsWith(Dados.PAINEL);
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (!r.isForMainFrame() || isFinishing()) return;
                Apps.aviso(PainelActivity.this, "Sem internet para abrir o painel.");
                finish();
            }
        });
        setContentView(web);
        web.loadUrl(Dados.PAINEL);
        web.requestFocus();
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        if (web != null) web.destroy();
        super.onDestroy();
    }
}
