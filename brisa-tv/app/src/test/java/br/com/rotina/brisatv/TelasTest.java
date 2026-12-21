package br.com.rotina.brisatv;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;
import static org.robolectric.Shadows.shadowOf;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;

import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import org.robolectric.shadows.ShadowAlertDialog;
import org.robolectric.shadows.ShadowPackageManager;

import java.io.File;
import java.io.FileOutputStream;

/** Confere o comportamento e, de quebra, gera as imagens do catálogo em docs/. */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 34, qualifiers = "pt-rBR-w960dp-h540dp-land-television-xhdpi")
public class TelasTest {
    private static final String TEMPO = "{\"current\":{\"temperature_2m\":24.4,\"weather_code\":2},"
            + "\"daily\":{\"temperature_2m_max\":[28.6],\"temperature_2m_min\":[19.2]}}";
    private static final String BOLSA = "{\"index\":{\"price\":167388.4,\"changePct\":1.40977},\"fx\":{\"price\":5.6466}}";

    private Context c;
    private Prefs prefs;

    @Before
    public void preparar() {
        // TV usa controle remoto, não toque: sem isso nenhum cartão recebe foco.
        InstrumentationRegistry.getInstrumentation().setInTouchMode(false);
        c = RuntimeEnvironment.getApplication();
        prefs = new Prefs(c);
        long agora = System.currentTimeMillis();
        prefs.guardar("tempo", TEMPO, agora);
        prefs.guardar("bolsa", BOLSA, agora);
    }

    private void instalar(String pacote) throws Exception {
        ShadowPackageManager pm = shadowOf(c.getPackageManager());
        ComponentName n = new ComponentName(pacote, pacote + ".Main");
        pm.addActivityIfNotPresent(n);
        IntentFilter f = new IntentFilter(Intent.ACTION_MAIN);
        f.addCategory(Intent.CATEGORY_LEANBACK_LAUNCHER);
        pm.addIntentFilterForActivity(n, f);
    }

    private <T extends Activity> T abrir(Class<T> tela) {
        ActivityController<T> a = Robolectric.buildActivity(tela).setup();
        shadowOf(Looper.getMainLooper()).idle();
        return a.get();
    }

    private void foto(Activity a, String nome) throws Exception {
        View v = a.getWindow().getDecorView();
        Bitmap b = Bitmap.createBitmap(v.getWidth(), v.getHeight(), Bitmap.Config.ARGB_8888);
        v.draw(new Canvas(b));
        assertEquals(1920, b.getWidth());
        File pasta = new File(System.getProperty("telas"));
        pasta.mkdirs();
        try (FileOutputStream o = new FileOutputStream(new File(pasta, nome))) {
            b.compress(Bitmap.CompressFormat.PNG, 100, o);
        }
    }

    private static View marcado(Activity a, String tag) {
        return a.getWindow().getDecorView().findViewWithTag(tag);
    }

    @Test
    public void inicioAbreAppInstaladoELojaParaOQueFalta() throws Exception {
        for (String p : new String[]{"com.google.android.youtube.tv", "com.amazon.amazonvideo.livingroom",
                "com.netflix.ninja", "com.globo.globotv"}) instalar(p);
        MainActivity a = abrir(MainActivity.class);
        assertEquals("youtube", a.getWindow().getCurrentFocus().getTag());
        foto(a, "inicio.png");

        marcado(a, "prime").performClick();
        assertEquals("com.amazon.amazonvideo.livingroom",
                shadowOf(a).getNextStartedActivity().getComponent().getPackageName());
        marcado(a, "disney").performClick();
        assertEquals("market://details?id=com.disney.disneyplus",
                shadowOf(a).getNextStartedActivity().getDataString());
    }

    @Test
    public void controleAlcancaTodosOsCartoes() {
        MainActivity a = abrir(MainActivity.class);
        View f = a.getWindow().getCurrentFocus();
        for (int n = 0; n < 4; n++) f = f.focusSearch(View.FOCUS_RIGHT);
        assertEquals("disney", f.getTag());
        f = f.focusSearch(View.FOCUS_DOWN);
        assertEquals("vlc", f.getTag());
        f = f.focusSearch(View.FOCUS_DOWN);
        assertEquals("Ajustes", ((android.widget.TextView) f).getText().toString());
        for (int n = 0; n < 3; n++) f = f.focusSearch(View.FOCUS_LEFT);
        assertEquals("Investimentos", ((android.widget.TextView) f).getText().toString());
        // Tudo cabe na tela, dentro da margem segura.
        int[] pos = new int[2];
        f.getLocationOnScreen(pos);
        assertTrue(pos[1] + f.getHeight() <= 1080 - 40);
    }

    @Test
    public void moverEEsconder() {
        MainActivity a = abrir(MainActivity.class);
        marcado(a, "vlc").performLongClick();
        AlertDialog d = ShadowAlertDialog.getLatestAlertDialog();
        shadowOf(d).clickOnItem(0);
        shadowOf(Looper.getMainLooper()).idle();
        assertEquals("vlc", prefs.visiveis().get(0).id);
        assertEquals("vlc", a.getWindow().getCurrentFocus().getTag());

        marcado(a, "vlc").performLongClick();
        shadowOf(ShadowAlertDialog.getLatestAlertDialog()).clickOnItem(1);
        shadowOf(Looper.getMainLooper()).idle();
        assertNull(marcado(a, "vlc"));
        assertEquals(9, prefs.visiveis().size());
        assertNotNull(a.getWindow().getCurrentFocus());

        prefs.restaurarServicos();
        assertEquals("youtube", prefs.visiveis().get(0).id);
        assertEquals(10, prefs.visiveis().size());
    }

    @Test
    public void ajustesLigaTelaInicial() throws Exception {
        AjustesActivity a = abrir(AjustesActivity.class);
        foto(a, "ajustes.png");
        assertFalse(AjustesActivity.ehTelaInicial(c));
        ViewGroup col = (ViewGroup) a.getWindow().getCurrentFocus().getParent();
        col.getChildAt(2).performClick();
        assertTrue(AjustesActivity.ehTelaInicial(c));
    }

    @Test
    public void novidadesEApps() throws Exception {
        foto(abrir(NovidadesActivity.class), "novidades.png");
        instalar("com.exemplo.radio");
        instalar("com.netflix.ninja");
        AppsActivity a = abrir(AppsActivity.class);
        assertEquals(2, Apps.todos(a).size());
        assertNotNull(a.getWindow().getCurrentFocus());
    }

    @Test
    public void leituraDosDados() throws Exception {
        assertEquals("24°", Dados.lerTempo(TEMPO)[0]);
        assertEquals("Poucas nuvens, máx. 29° e mín. 19°", Dados.lerTempo(TEMPO)[1]);
        assertEquals("Ibovespa 167.388 (+1,41%), dólar R$ 5,65", Dados.lerBolsa(BOLSA));
        assertTrue(Dados.lerCidades("{}").isEmpty());
        assertTrue(Dados.urlTempo(-23.5f, -46.6f).contains("latitude=-23.5000&longitude=-46.6000"));
    }

    @Test
    @Config(sdk = 21, qualifiers = "pt-rBR-w960dp-h540dp-land-television-xhdpi")
    @GraphicsMode(GraphicsMode.Mode.LEGACY)
    public void abreEmAndroidAntigo() {
        assertNotNull(abrir(MainActivity.class).getWindow().getCurrentFocus());
        assertNotNull(abrir(AjustesActivity.class).getWindow().getCurrentFocus());
    }
}
