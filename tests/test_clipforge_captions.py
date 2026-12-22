def test_verified_audio_corrects_a_low_confidence_phrase_without_moving_other_words():
    from clipforge_captions import reconcile
    words = [dict(word=t, start=i, end=i+1, probability=prob)
             for i, (t, prob) in enumerate([(" The", .9), (" pass", .4), (" word.", .5),
                                            (" Go", .95), (" now.", .99)])]
    transcript = {"language": "en", "segments": [
        {"start": 0, "end": 3, "text": " The pass word.", "words": words[:3]},
        {"start": 3, "end": 5, "text": " Go now.", "words": words[3:]}]}
    checked = [words[0], dict(word=" password,", start=1.1, end=2.95, probability=.98),
               words[3], dict(word=" home.", start=4, end=5, probability=.82)]
    assert reconcile(transcript, 0, 5, checked) == 1
    assert transcript["text"] == "The password. Go now."
    first, second = transcript["segments"]
    assert first["text"].strip() == "The password."
    assert first["words"][1]["start"] == 1 and first["words"][1]["end"] == 3
    assert second["words"] == words[3:]


def test_caption_review_does_not_insert_missing_speech_or_rewrite_numbers():
    from clipforge_captions import reconcile
    words = [dict(word=t, start=i, end=i+1, probability=.4)
             for i,t in enumerate([" At", " 12", " sharp."])]
    transcript = {"language": "en", "segments": [
        {"start": 0, "end": 3, "text": " At 12 sharp.", "words": words}]}
    checked = [words[0], dict(word=" 14", start=1, end=2, probability=.99), words[2],
               dict(word=" Tomorrow.", start=3, end=4, probability=1)]
    assert reconcile(transcript, 0, 4, checked) == 0
    assert transcript["segments"][0]["text"] == " At 12 sharp."


def test_caption_alignment_stays_within_the_sentence_when_fillers_disappear():
    from clipforge_captions import reconcile
    words = [dict(word=t, start=i, end=i+1, probability=.45)
             for i, t in enumerate([" A", " stair", " way.", " Um,", " and", " way", " up."])]
    transcript = {"segments": [
        {"text": " A stair way.", "words": words[:3]},
        {"text": " Um, and way up.", "words": words[3:]}]}
    checked = [words[0], dict(word=" staircase.", start=1.1, end=2.95, probability=.99),
               *words[4:]]
    assert reconcile(transcript, 0, 7, checked) == 1
    assert transcript["text"] == "A staircase. Um, and way up."


def test_review_leaves_confident_or_poorly_aligned_words_intact():
    from clipforge_captions import reconcile
    words = [dict(word=" green", start=0, end=1, probability=.90),
             dict(word=" and", start=1, end=2, probability=.99),
             dict(word=" blue.", start=2, end=3, probability=.32)]
    transcript = {"segments": [{"text": " green and blue.", "words": words}]}
    checked = [dict(word=" red", start=0, end=1, probability=.99), words[1],
               dict(word=" gold.", start=2.6, end=3, probability=.99)]
    assert reconcile(transcript, 0, 3, checked) == 0
    assert transcript["segments"][0]["text"] == " green and blue."


def test_speech_hints_follow_the_project_without_affecting_other_recordings(monkeypatch, tmp_path):
    import wave
    from types import SimpleNamespace
    import transcribe_backends as asr

    audio = tmp_path / 'clip.wav'
    with wave.open(str(audio), 'wb') as wav:
        wav.setparams((1, 2, 16000, 0, 'NONE', ''))
        wav.writeframes(bytes(32000))
    requests = []

    def speech(path, **params):
        requests.append(params)
        return [], SimpleNamespace(language='en', duration=1)

    monkeypatch.setattr(asr, 'run_whisper_transcription', speech)
    monkeypatch.setenv('CLIPFORGE', '1')
    monkeypatch.setenv('CLIPFORGE_PROFILE', 'gaming')
    monkeypatch.setenv('CLIPFORGE_GAME', 'league')
    monkeypatch.setenv('CLIPFORGE_VOCABULARY', 'Caps, Mikyx')
    asr.transcribe_media(str(audio))
    monkeypatch.setenv('CLIPFORGE_PROFILE', 'podcast')
    monkeypatch.setenv('CLIPFORGE_VOCABULARY', '')
    asr.transcribe_media(str(audio))
    assert 'Mikyx' in requests[0]['hotwords'] and 'Baron Nashor' in requests[0]['hotwords']
    assert not requests[1].get('hotwords')


def test_explicit_project_spelling_preserves_word_times_and_punctuation(monkeypatch):
    from types import SimpleNamespace
    import transcribe_backends as asr

    def speech(path, **params):
        word = SimpleNamespace(word=' Silas,', start=.2, end=.6)
        line = SimpleNamespace(text=' Silas,', start=0, end=1, words=[word])
        return [line], SimpleNamespace(language='en')

    monkeypatch.setattr(asr, 'run_whisper_transcription', speech)
    monkeypatch.setenv('CLIPFORGE', '1')
    monkeypatch.setenv('CLIPFORGE_PROFILE', 'esports')
    monkeypatch.setenv('CLIPFORGE_VOCABULARY', 'silas=Sylas, Caps')
    data = asr._transcribe_with_whisper('audio.wav')
    line, = data['segments']
    assert data['text'] == 'Sylas,' and line['text'] == ' Sylas,'
    assert line['words'] == [dict(word=' Sylas,', start=.2, end=.6)]
    monkeypatch.setenv('CLIPFORGE_VOCABULARY', '')
    assert asr._transcribe_with_whisper('audio.wav')['text'] == 'Silas,'


def test_co_stream_recovers_a_missing_call_and_replaces_a_misheard_phrase():
    from clipforge_captions import reconcile_game
    def w(text, t, prob=.96):
        return dict(start=t, end=t+.35, word=text, probability=prob)
    first = [w("Watch", 0), w("this.", .4), w("No", 4), w("way!", 4.4),
             w("bad", 5, .15), w("spelling", 5.5, .28), w("again!", 6.4), w("Later.", 9)]
    checked = [*first[:2], w("They", 1.5), w("stole", 2), w("it!", 2.5), *first[2:4],
               w("Baron", 5), w("is", 5.4), w("gone", 5.9), first[6]]
    transcript = {"segments": [{"text": "", "start": 0, "end": 10, "words": first}]}
    assert reconcile_game(transcript, 0, 7, checked) == 2
    assert transcript["text"] == "Watch this. They stole it! No way! Baron is gone again! Later."
    result = transcript["segments"][0]["words"]
    assert all(a["end"] <= b["start"] for a, b in zip(result, result[1:]))
    assert result[-1] == first[-1]


def test_co_stream_rejects_an_unsupported_number_and_mistimed_insertion():
    from clipforge_captions import reconcile_game
    def w(text, t, prob=.96):
        return dict(start=t, end=t+.4, word=text, probability=prob)
    first = [w("Only", 0), w("15", .5, .2), w("alive.", 1), w("Oh!", 5)]
    checked = [first[0], w("50", .5), first[2], w("I", 3, .05), w("won!", 3.5, .06), first[3]]
    data = {"segments": [dict(words=first, text="Only 15 alive. Oh!", start=0, end=6)]}
    assert not reconcile_game(data, 0, 6, checked)
    assert data["segments"][0]["words"] == first


def test_game_review_deduplicates_an_overlap_and_reaches_the_last_syllable():
    from types import SimpleNamespace
    import numpy as np
    from clipforge_captions import _windows

    class Model:
        calls = 0

        def transcribe(self, audio, **opts):
            self.calls += 1
            def word(t, text):
                return SimpleNamespace(start=t, end=t+.25, probability=.95, word=" " + text)
            if self.calls == 1:
                result = [word(16, "Watch"), word(18, "that")]
            else:
                result = [word(1, "that"), word(2.5, "play!")]
            return [SimpleNamespace(words=result)], None
    result = _windows(np.zeros(20*16000), Model(), 100, "", lambda text: text, [117])
    assert [w["word"].strip() for w in result] == ["Watch", "that", "play!"]
    assert result[-1]["end"] == 119.75


def test_game_review_drops_a_truncated_clause_without_removing_a_negation():
    from clipforge_captions import reconcile_game
    def w(text, t, prob=.96):
        return dict(start=t, end=t+.35, word=text, probability=prob)
    first = [w("Watch.", 0), w("What?", 5)]
    checked = [first[0], w("They", 1), w("didn't", 1.5, .61), w("win!", 2),
               w("and", 2.5), w("then-", 3), w("Wow!", 4), first[1]]
    data = {"segments": [dict(words=first, text="Watch. What?", start=0, end=6)]}
    assert reconcile_game(data, 0, 6, checked) == 1
    assert data["text"] == "Watch. They didn't win! Wow! What?"
