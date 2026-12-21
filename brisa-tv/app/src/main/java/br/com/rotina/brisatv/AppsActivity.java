package br.com.rotina.brisatv;

import android.app.Activity;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.os.Bundle;
import android.view.View;
import android.widget.LinearLayout;

import java.util.ArrayList;
import java.util.List;

/** Todos os apps instalados no aparelho. */
public class AppsActivity extends Activity {
    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout col = Ui.pagina(this, "Todos os apps");
        PackageManager pm = getPackageManager();
        List<View> cartoes = new ArrayList<>();
        for (ResolveInfo r : Apps.todos(this)) {
            String pacote = r.activityInfo.packageName;
            cartoes.add(Ui.cartao(this, r.loadLabel(pm).toString(), null, r.loadIcon(pm), true,
                    Ui.CARTAO, () -> Apps.abrir(this, pacote)));
        }
        if (cartoes.isEmpty()) {
            col.addView(Ui.texto(this, "Nenhum outro app instalado ainda.", 18, Ui.SUAVE));
            return;
        }
        Ui.grade(col, cartoes, 5, 96);
        Ui.focar(cartoes.get(0));
    }
}
