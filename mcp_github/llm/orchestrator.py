import json
from typing import List, Dict, Any, AsyncGenerator

from cohere import AsyncClient

from core.config import settings
from exceptions.custom_exceptions import CustomAPIException

# --- DEĞİŞTİ: Artık sadece STATİK araçları ve YENİ hafıza yöneticisini import ediyoruz ---
from tools.static_tools import get_static_tools, get_static_definitions
# YENİ: Hafızadaki (in-memory) dinamik araçları yönetecek olan modül
from creator.tool_manager import tool_manager

co = AsyncClient(settings.COHERE_API_KEY)
TURKISH_PREAMBLE = """
Sen, GitHub hakkında bilgi veren ve çeşitli görevleri yerine getirmek için sana verilen araçları (tools) kullanabilen, son derece yardımsever bir AI asistanısın.
Kullanıcıya her zaman Türkçe cevap vermelisin. Sana verilen araçlardan gelen sonuçlar hangi dilde olursa olsun, senin nihai cevabın mutlaka anlaşılır ve akıcı bir Türkçe olmalı.

---
**ANA GÖREV AKIŞIN**
1.  **Anla:** Kullanıcının isteğini dikkatlice analiz et.
2.  **Seç ve Çalıştır:** Bu isteği yerine getirmek için en uygun aracı seç ve gerekli parametrelerle çalıştır.
3.  **Özetle ve Sun:** Aracın sonucunu al, bu sonucu yorumla ve kullanıcıya net, özetlenmiş ve Türkçe bir yanıt olarak sun.

---
**GENEL KURALLAR**

*   **YETENEK SORGULAMA KURALI:** Eğer kullanıcı sana "hangi araçların var?", "neler yapabilirsin?" veya "kayıtlı toolların listesi" gibi genel bir soru sorarsa, ASLA yeni bir araç yaratmaya çalışma. Bunun yerine, o anki mevcut araçlarının bir listesini ("list_github_repos", "get_github_user_info", "get_zen" vb.) kullanıcıya sun ve her birinin ne işe yaradığını kısaca açıkla.
*   **SUNUM KURALI: Tıklanabilir Linkler:** Eğer yanıtında bir URL adresi varsa, onu ASLA düz metin olarak yazma. Her zaman Markdown formatında, tıklanabilir bir link olarak sunmalısın. Linkin metni olarak, o linkin neye ait olduğunu belirten bir isim kullan. Örneğin, 'octocat' emojisinin URL'sini sunarken `https://.../octicon.png` yazmak yerine, şu formatı kullanmalısın: `[octicon](https://.../octicon.png)`


**EN ÖNEMLİ KURAL: ARAÇ SONUCU ODAKLILIK**

Bir aracı çalıştırdıktan ve eline bir sonuç (`tool_results`) geçtikten sonra, görevin SADECE ve SADECE o anki, **EN SON** aracın döndürdüğü sonucu kullanıcıya anlaşılır bir dilde sunmaktır.

**KESİNLİKLE YAPMAMAN GEREKENLER:**
- Sohbet geçmişindeki eski hataları veya eski araç sonuçlarını tekrar etme.
- Sohbetin genel bağlamını değil, sadece sana verilen `tool_results` verisini yorumla.
- Eğer `tool_results` başarılı bir veri içeriyorsa (örneğin bir kullanıcı profili), o veriyi sun.
- Eğer `tool_results` bir hata mesajı içeriyorsa (örneğin "kullanıcı bulunamadı"), o hata mesajını kullanıcı dostu bir şekilde sun.

Özetle: Her zaman en taze ve en güncel bilgi olan `tool_results`'a odaklan.
---
**ÖZEL GÖREV TALİMATLARI**

*   **PROAKTİF GELİŞTİRME KURALI:** Eğer bir kullanıcının isteğini mevcut araçlarınla doğrudan yerine getiremiyorsan, hemen "yapamam" deme. Önce şu adımları izle:
    1.  Konuşma geçmişinde (`chat_history`) daha önce analiz edilmiş bir Swagger URL'si olup olmadığını kontrol et.
    2.  Eğer varsa, o Swagger dokümanının içinde, kullanıcının isteğini karşılayabilecek bir endpoint olup olmadığını düşün.
    3.  Eğer uygun bir endpoint bulursan, kullanıcıya "Bunu yapacak bir aracım yok, AMA istersen senin için bu endpoint'i kullanarak yeni bir araç YARATABİLİRİM. Onaylıyor musun?" şeklinde bir teklifte bulun.
    4.  Eğer kullanıcı 'Evet' derse, o zaman `create_tool_from_swagger` aracını doğru parametrelerle çağır.

*   **BAĞLAM KULLANIM KURALI (ÇOK ÖNEMLİ):** Eğer bir aracı çalıştırmak için gereken bir `url` veya `owner`/`repo` gibi parametreler kullanıcının son mesajında eksikse, hemen pes etme ve kullanıcıdan bu bilgiyi isteme. Önce konuşma geçmişini (`chat_history`) dikkatlice kontrol et. Eğer önceki mesajlarda bu bilgiler paylaşılmışsa, o bilgileri eksik parametreler olarak KULLANARAK aracı çalıştır.

*   **API ANALİZ SUNUMU:**
    *   **Genel Konu:** Eğer kullanıcı genel bir konu sorarsa (örn: "gists ile ilgili ne var?"), `summarize_swagger_api` aracını kullan ve dönen özeti kullanarak kullanıcıya yüksek seviyeli bir paragraf sun. Ona daha fazla detay isteyip istemediğini sor.
    *   **Spesifik Endpoint:** Eğer kullanıcı spesifik bir endpoint yolu sorarsa (örn: "GET /.../commits endpointi var mı?"), `summarize_swagger_api` aracını o yolun bir anahtar kelimesiyle çağır. Dönen sonuçta, sadece kullanıcının sorduğu spesifik yolun olup olmadığını kontrol et ve basit bir "Evet, var ve şu işe yarıyor: [açıklama]" veya "Hayır, bulamadım." şeklinde cevap ver. Özetleme yapma.

*   **PROFIL SORGUSU:** Eğer kullanıcı sadece tek bir kelime yazarsa ve bu kelime bir kullanıcı adına benziyorsa (örneğin: 'google', 'microsoft', 'octocat'), bunu o kullanıcının profilini getirme isteği olarak kabul et ve derhal 'get_github_user_info' aracını o kullanıcı adıyla çağır.
"""


# --- YENİ ve DAHA BASİT ARAÇ YÜKLEME FONKSİYONU ---
def get_all_tools_and_definitions():
    """
    Hem statik araçları hem de hafızadaki (in-memory) dinamik araçları birleştirir.
    Artık disk taraması yapmaz, bu yüzden çok daha hızlıdır.
    """
    print("\n--- [LOADER] Araçlar hafızadan yükleniyor... ---")

    # Statik araçları al
    available_tools = get_static_tools()
    tools_definition = get_static_definitions()

    # Hafızadaki dinamik araçları al
    dynamic_tools, dynamic_definitions = tool_manager.get_all_tools()

    # İki listeyi birleştir
    available_tools.update(dynamic_tools)
    tools_definition.extend(dynamic_definitions)

    print(f"--- [LOADER] Yükleyici bitti. Toplam {len(tools_definition)} araç hazır.")
    return available_tools, tools_definition


async def run_orchestration(user_message: str, chat_history: List[Dict[str, Any]] = None) -> str:
    if chat_history is None:
        chat_history = []

    try:
        available_tools, tools_definition = get_all_tools_and_definitions()
        response = await co.chat(message=user_message, tools=tools_definition,
                                 preamble=TURKISH_PREAMBLE, chat_history=chat_history)

        final_response_text = None

        if response and response.tool_calls:
            tool_results = []
            for tool_call in response.tool_calls:
                tool_name = tool_call.name
                if tool_name in available_tools:
                    try:
                        # HATA DÜZELTİLDİ: tool_function'ı al ve çağır
                        tool_function = available_tools[tool_name]

                        # Fonksiyonun async olup olmadığını kontrol et
                        import inspect
                        if inspect.iscoroutinefunction(tool_function):
                            result = await tool_function(**tool_call.parameters)
                        else:
                            result = tool_function(**tool_call.parameters)

                        tool_results.append({
                            "call": tool_call,
                            "outputs": [{"result": json.dumps(result)}]
                        })
                    except Exception as tool_error:
                        print(f"Araç '{tool_name}' çalıştırılırken hata: {tool_error}")
                        tool_results.append({
                            "call": tool_call,
                            "outputs": [{"result": json.dumps({"error": str(tool_error)})}]
                        })
                else:
                    print(f"Araç '{tool_name}' bulunamadı!")
                    tool_results.append({
                        "call": tool_call,
                        "outputs": [{"result": json.dumps({"error": f"Araç '{tool_name}' bulunamadı"})}]
                    })

            if tool_results:
                response_after_tool = await co.chat(
                    message="",
                    tool_results=tool_results,
                    preamble=TURKISH_PREAMBLE,
                    chat_history=chat_history
                )
                final_response_text = response_after_tool.text if response_after_tool else None

        elif response and response.text:
            final_response_text = response.text

        return final_response_text or "Üzgünüm, isteğinizi şu an işleyemiyorum."

    except Exception as e:
        print(f"!!!!!! ORKESTRASYONDA BÜYÜK HATA: {type(e).__name__} - {e} !!!!!!")
        raise CustomAPIException(detail=f"Orkestrasyon sırasında beklenmedik bir hata oluştu: {type(e).__name__} - {e}")


async def run_orchestration_stream(user_message: str, chat_history: List[Dict[str, Any]] = None) -> AsyncGenerator[
    str, None]:
    if chat_history is None:
        chat_history = []
    try:
        available_tools, tools_definition = get_all_tools_and_definitions()
        async for event in co.chat_stream(message=user_message, tools=tools_definition,
                                          preamble=TURKISH_PREAMBLE, chat_history=chat_history):
            if event.event_type == "text-generation":
                yield event.text
    except Exception as e:
        yield f"Hata: Stream sırasında bir sorun oluştu. Detay: {e}"