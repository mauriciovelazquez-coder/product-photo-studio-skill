import CoreImage
import Foundation
import ImageIO
import UniformTypeIdentifiers
import Vision

struct CliError: Error, CustomStringConvertible {
    let description: String
}

func fail(_ message: String) -> Never {
    fputs("Error: \(message)\n", stderr)
    exit(1)
}

func jsonEscape(_ value: String) -> String {
    var out = "\""
    for ch in value {
        switch ch {
        case "\"": out += "\\\""
        case "\\": out += "\\\\"
        case "\n": out += "\\n"
        case "\r": out += "\\r"
        case "\t": out += "\\t"
        default: out.append(ch)
        }
    }
    out += "\""
    return out
}

func parseArgs(_ args: [String]) throws -> (input: String, output: String, trim: Bool, padding: Int) {
    var positional: [String] = []
    var trim = false
    var padding: Int? = nil

    var i = 0
    while i < args.count {
        let arg = args[i]
        if arg == "--trim" {
            trim = true
        } else if arg == "--padding" {
            i += 1
            guard i < args.count, let val = Int(args[i]), val >= 0 else {
                throw CliError(description: "--padding requiere un número entero >= 0.")
            }
            padding = val
        } else if arg.hasPrefix("--padding=") {
            let raw = String(arg.dropFirst("--padding=".count))
            guard let val = Int(raw), val >= 0 else {
                throw CliError(description: "--padding requiere un número entero >= 0.")
            }
            padding = val
        } else if arg.hasPrefix("-") {
            throw CliError(description: "Opción desconocida: \(arg)")
        } else {
            positional.append(arg)
        }
        i += 1
    }

    guard positional.count == 2 else {
        throw CliError(description: "Uso: remove_bg <input_path> <output_png_path> [--trim] [--padding <px>]")
    }

    let resolvedPadding = padding ?? (trim ? 24 : 0)
    return (positional[0], positional[1], trim, resolvedPadding)
}

func trimAndPad(cgImage: CGImage, padding: Int) throws -> CGImage {
    let width = cgImage.width
    let height = cgImage.height
    let bytesPerPixel = 4
    let bytesPerRow = width * bytesPerPixel
    var buffer = [UInt8](repeating: 0, count: bytesPerRow * height)

    guard let colorSpace = CGColorSpace(name: CGColorSpace.sRGB) else {
        throw CliError(description: "No se pudo inicializar el espacio de color sRGB.")
    }

    let bitmapInfo = CGImageAlphaInfo.premultipliedLast.rawValue | CGBitmapInfo.byteOrder32Big.rawValue
    guard let readCtx = CGContext(
        data: &buffer,
        width: width,
        height: height,
        bitsPerComponent: 8,
        bytesPerRow: bytesPerRow,
        space: colorSpace,
        bitmapInfo: bitmapInfo
    ) else {
        throw CliError(description: "No se pudo crear el contexto para recortar la imagen.")
    }

    readCtx.draw(cgImage, in: CGRect(x: 0, y: 0, width: width, height: height))

    var minX = width
    var minY = height
    var maxX = -1
    var maxY = -1

    for y in 0..<height {
        let rowOffset = y * bytesPerRow
        for x in 0..<width {
            let alpha = buffer[rowOffset + x * bytesPerPixel + 3]
            if alpha > 8 {
                if x < minX { minX = x }
                if x > maxX { maxX = x }
                if y < minY { minY = y }
                if y > maxY { maxY = y }
            }
        }
    }

    guard maxX >= minX && maxY >= minY else {
        throw CliError(description: "La máscara resultante quedó completamente transparente.")
    }

    let cropRect = CGRect(
        x: minX,
        y: minY,
        width: maxX - minX + 1,
        height: maxY - minY + 1
    )
    guard let cropped = cgImage.cropping(to: cropRect) else {
        throw CliError(description: "No se pudo recortar el bounding box del objeto.")
    }

    if padding <= 0 {
        return cropped
    }

    let outW = cropped.width + padding * 2
    let outH = cropped.height + padding * 2
    guard let outCtx = CGContext(
        data: nil,
        width: outW,
        height: outH,
        bitsPerComponent: 8,
        bytesPerRow: outW * 4,
        space: colorSpace,
        bitmapInfo: bitmapInfo
    ) else {
        throw CliError(description: "No se pudo crear el lienzo con padding.")
    }

    outCtx.clear(CGRect(x: 0, y: 0, width: outW, height: outH))
    outCtx.draw(cropped, in: CGRect(x: padding, y: padding, width: cropped.width, height: cropped.height))
    guard let padded = outCtx.makeImage() else {
        throw CliError(description: "No se pudo generar la imagen final con padding.")
    }
    return padded
}

do {
    let opts = try parseArgs(Array(CommandLine.arguments.dropFirst()))
    let inputURL = URL(fileURLWithPath: opts.input)
    let outputURL = URL(fileURLWithPath: opts.output)

    guard FileManager.default.fileExists(atPath: inputURL.path) else {
        throw CliError(description: "No existe el archivo de entrada: \(inputURL.path)")
    }

    guard let sourceImage = CIImage(contentsOf: inputURL, options: [.applyOrientationProperty: true]) else {
        throw CliError(description: "No se pudo cargar la imagen: \(inputURL.path)")
    }

    let request = VNGenerateForegroundInstanceMaskRequest()
    let handler = VNImageRequestHandler(ciImage: sourceImage, options: [:])
    try handler.perform([request])

    guard let observation = request.results?.first, !observation.allInstances.isEmpty else {
        throw CliError(description: "Apple Vision no detectó un objeto principal en la imagen.")
    }

    let maskBuffer = try observation.generateScaledMaskForImage(
        forInstances: observation.allInstances,
        from: handler
    )
    let maskImage = CIImage(cvPixelBuffer: maskBuffer)

    guard let blendFilter = CIFilter(name: "CIBlendWithMask") else {
        throw CliError(description: "No se pudo inicializar CIBlendWithMask.")
    }
    blendFilter.setValue(sourceImage, forKey: kCIInputImageKey)
    blendFilter.setValue(CIImage.empty(), forKey: kCIInputBackgroundImageKey)
    blendFilter.setValue(maskImage, forKey: kCIInputMaskImageKey)

    guard let outputCI = blendFilter.outputImage else {
        throw CliError(description: "Falló la composición del primer plano.")
    }

    let ciContext = CIContext(options: [.useSoftwareRenderer: false])
    guard let srgb = CGColorSpace(name: CGColorSpace.sRGB),
          let renderedCG = ciContext.createCGImage(
              outputCI,
              from: sourceImage.extent,
              format: .RGBA8,
              colorSpace: srgb
          ) else {
        throw CliError(description: "No se pudo renderizar la imagen RGBA.")
    }

    var finalCG = renderedCG
    if opts.trim {
        finalCG = try trimAndPad(cgImage: renderedCG, padding: opts.padding)
    }

    try FileManager.default.createDirectory(
        at: outputURL.deletingLastPathComponent(),
        withIntermediateDirectories: true
    )

    guard let destination = CGImageDestinationCreateWithURL(
        outputURL as CFURL,
        UTType.png.identifier as CFString,
        1,
        nil
    ) else {
        throw CliError(description: "No se pudo crear el archivo PNG destino: \(outputURL.path)")
    }

    CGImageDestinationAddImage(destination, finalCG, nil)
    guard CGImageDestinationFinalize(destination) else {
        throw CliError(description: "No se pudo escribir el PNG final en disco.")
    }

    let json = "{\"input\":\(jsonEscape(inputURL.path)),\"output\":\(jsonEscape(outputURL.path)),\"width\":\(finalCG.width),\"height\":\(finalCG.height),\"trimmed\":\(opts.trim ? "true" : "false")}"
    print(json)
} catch {
    fail("\(error)")
}
