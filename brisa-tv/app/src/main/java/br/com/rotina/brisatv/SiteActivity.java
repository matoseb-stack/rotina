package br.com.rotina.brisatv;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.PermissionRequest;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

/**
 * Abre um serviço pelo site. A página do YouTube já é feita para controle e recebe as teclas
 * direto; as outras são de computador e ganham um ponteiro movido pelas setas.
 */
public class SiteActivity extends Activity {
    private static final String URL = "url";
    private static final String COMPUTADOR = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
            + " (KHTML, like Gecko) Chrome/%s Safari/537.36";

    private FrameLayout raiz;
    private FrameLayout pagina;
    private WebView web;
    private WebChromeClient chrome;
    private Ponteiro ponteiro;
    private View telaCheia;
    private WebChromeClient.CustomViewCallback sairDaTelaCheia;
    private boolean voltarSegurado;

    static void abrir(Context c, String url) {
        c.startActivity(new Intent(c, SiteActivity.class).putExtra(URL, url));
    }

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        String url = getIntent().getStringExtra(URL);
        if (url == null) {
            finish();
            return;
        }
        try {
            web = new WebView(this);
        } catch (RuntimeException e) {
            // Alguns aparelhos de TV vêm sem o WebView do Android.
            Apps.aviso(this, "Este aparelho não consegue abrir sites. Instale o \"Android System WebView\".");
            finish();
            return;
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        boolean paraControle = url.equals(Servicos.YOUTUBE.site);
        configurar(paraControle);

        raiz = new FrameLayout(this);
        pagina = new FrameLayout(this);
        pagina.addView(web, new FrameLayout.LayoutParams(-1, -1));
        raiz.addView(pagina, new FrameLayout.LayoutParams(-1, -1));
        if (!paraControle) {
            ponteiro = new Ponteiro(this, pagina);
            raiz.addView(ponteiro, new FrameLayout.LayoutParams(-1, -1));
            Apps.aviso(this, "Setas movem o ponteiro, OK clica. Segure Voltar para sair.");
        }
        setContentView(raiz);
        web.loadUrl(url);
        web.requestFocus();
    }

    @SuppressLint("SetJavaScriptEnabled")
    private void configurar(boolean paraControle) {
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setUserAgentString(identificacao(s.getUserAgentString(), paraControle));
        s.setUseWideViewPort(true);
        s.setLoadWithOverviewMode(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, true);
        web.setBackgroundColor(0xFF000000);
        web.setWebViewClient(new WebViewClient() {
            @Override
            @SuppressWarnings("deprecation")
            public boolean shouldOverrideUrlLoading(WebView v, String url) {
                // Páginas tentam abrir "intent://" e "market://"; aqui só segue endereço comum.
                return !url.startsWith("https://") && !url.startsWith("http://");
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (!r.isForMainFrame() || isFinishing()) return;
                Apps.aviso(SiteActivity.this, "O site não abriu. Veja Ajustes > Verificar aparelho.");
                finish();
            }

            @Override
            public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
                // Falta de memória derruba a página; sem isto derrubaria o app inteiro.
                Apps.aviso(SiteActivity.this, "O aparelho ficou sem memória. Feche outros apps e tente de novo.");
                finish();
                return true;
            }
        });
        chrome = new WebChromeClient() {
            @Override
            public void onPermissionRequest(PermissionRequest p) {
                // Só vídeo protegido; câmera e microfone nunca.
                for (String r : p.getResources()) {
                    if (r.equals(PermissionRequest.RESOURCE_PROTECTED_MEDIA_ID)) {
                        p.grant(new String[]{r});
                        return;
                    }
                }
                p.deny();
            }

            @Override
            public void onShowCustomView(View v, CustomViewCallback c) {
                telaCheia = v;
                sairDaTelaCheia = c;
                pagina.addView(v, new FrameLayout.LayoutParams(-1, -1));
            }

            @Override
            public void onHideCustomView() {
                if (telaCheia == null) return;
                pagina.removeView(telaCheia);
                telaCheia = null;
                sairDaTelaCheia.onCustomViewHidden();
                web.requestFocus();
            }

            @Override
            public void onCloseWindow(WebView v) {
                finish(); // "Sair" do próprio YouTube.
            }
        };
        web.setWebChromeClient(chrome);
    }

    /** YouTube: a do aparelho, sem a marca de celular. Demais: de computador, para não pedirem o app. */
    static String identificacao(String original, boolean paraControle) {
        if (paraControle) return original.replace(" Mobile", "");
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("Chrome/([\\d.]+)").matcher(original);
        return String.format(COMPUTADOR, m.find() ? m.group(1) : "120.0.0.0");
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent e) {
        if (web == null) return super.dispatchKeyEvent(e);
        if (e.getKeyCode() == KeyEvent.KEYCODE_BACK) {
            if (e.getAction() == KeyEvent.ACTION_DOWN) {
                if (e.getRepeatCount() == 0) voltarSegurado = false;
                else if (e.isLongPress() && !voltarSegurado) {
                    voltarSegurado = true;
                    finish();
                }
            } else if (!voltarSegurado && !e.isCanceled()) {
                voltar();
            }
            return true;
        }
        return ponteiro != null && ponteiro.tecla(e) || super.dispatchKeyEvent(e);
    }

    private void voltar() {
        if (telaCheia != null) {
            chrome.onHideCustomView();
        } else if (ponteiro == null) {
            // O YouTube de TV entende Esc como o botão Voltar do controle.
            web.dispatchKeyEvent(new KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_ESCAPE));
            web.dispatchKeyEvent(new KeyEvent(KeyEvent.ACTION_UP, KeyEvent.KEYCODE_ESCAPE));
        } else if (web.canGoBack()) {
            web.goBack();
        } else {
            finish();
        }
    }

    @Override
    protected void onPause() {
        if (web != null) {
            web.onPause();
            CookieManager.getInstance().flush(); // Mantém o login mesmo se tirarem da tomada.
        }
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (web != null) web.onResume();
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            if (pagina != null) pagina.removeAllViews();
            web.destroy();
        }
        super.onDestroy();
    }
}
