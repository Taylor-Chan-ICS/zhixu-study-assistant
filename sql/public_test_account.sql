-- Shared account for local course testing. Keep existing accounts and their data.
INSERT INTO public.users (login_name, password_hash, answer_style)
SELECT 'public', 'pbkdf2_sha256$600000$fcafa43fffc601bb7828575a693d6a7a$c8fce638a10231eb31d5dcd6886a8912a9ac06d5088e9afda7cec0017ef02427', 'basic'
WHERE NOT EXISTS (SELECT 1 FROM public.users WHERE lower(login_name) = 'public')
ON CONFLICT (login_name) DO NOTHING;
